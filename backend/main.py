from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
import os
import random

from database import init_db, get_db
from models import Paper, UserPreference, UserFeedback
from arxiv_fetcher import fetch_recent_papers
from recommender import get_personalized_recommendations
from arxiv_categories import ARXIV_CATEGORIES, ALL_CATEGORIES, DEFAULT_SELECTED

app = FastAPI(title="ArXiv Paper Recommender")

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup_event():
    init_db()

@app.get("/api/health")
async def health_check():
    return {"status": "ok"}

@app.get("/api/papers/today")
async def get_todays_papers(force_refresh: bool = False, page: int = 1, per_page: int = 100, db: Session = Depends(get_db)):
    """Get today's personalized paper recommendations"""
    
    # Check if we already fetched papers today
    today = datetime.now().date()
    existing_papers = db.query(Paper).filter(
        Paper.fetched_date == today
    ).all()
    
    # If force_refresh is True, delete existing papers and fetch new ones
    if force_refresh and existing_papers:
        print(f"Force refresh: Deleting {len(existing_papers)} existing papers...")
        for paper in existing_papers:
            db.delete(paper)
        db.commit()
        existing_papers = []
        print("Existing papers deleted")
    
    if not existing_papers:
        # Get selected categories from user preferences
        categories_pref = db.query(UserPreference).filter(
            UserPreference.key == 'selected_categories'
        ).first()
        
        if categories_pref and categories_pref.value:
            selected_categories = [c.strip() for c in categories_pref.value.split(',') if c.strip()]
        else:
            # Default to cs.AI if no preference set
            selected_categories = ['cs.AI']
        
        # Ensure we have at least one category
        if not selected_categories:
            selected_categories = ['cs.AI']
        
        print(f"Fetching papers from ArXiv (categories: {selected_categories}, last 24 hours)...")
        papers = fetch_recent_papers(categories=selected_categories, max_results=2000, days_back=1)
        print(f"Fetched {len(papers)} total papers from ArXiv")
        
        # Filter to papers from last 24 hours only
        today_papers = []
        yesterday = today - timedelta(days=1)
        for paper_data in papers:
            paper_date = paper_data.get('published')
            # Include papers from last 24 hours only
            if paper_date and (paper_date >= yesterday):
                today_papers.append(paper_data)
        
        # Sort by date (most recent first)
        today_papers.sort(key=lambda x: x.get('published') or datetime.min.date(), reverse=True)
        
        print(f"Filtered to {len(today_papers)} papers from last 24 hours")
        print(f"Saving papers to database...")
        
        # Save to database (avoid duplicates by arxiv_id, but allow same paper on different days)
        saved_count = 0
        skipped_count = 0
        for paper_data in today_papers:
            # Check if paper already exists with today's fetched_date
            existing = db.query(Paper).filter(
                Paper.arxiv_id == paper_data['id'],
                Paper.fetched_date == today
            ).first()
            if not existing:
                paper = Paper(
                    arxiv_id=paper_data['id'],
                    title=paper_data['title'],
                    authors=', '.join(paper_data['authors']),
                    abstract=paper_data['summary'],
                    published_date=paper_data['published'],
                    categories=', '.join(paper_data['categories']),
                    pdf_url=paper_data['pdf_url'],
                    fetched_date=today
                )
                db.add(paper)
                saved_count += 1
            else:
                skipped_count += 1
        db.commit()
        
        print(f"Saved {saved_count} new papers to database (skipped {skipped_count} duplicates)")
        
        # Query again to get papers with IDs
        existing_papers = db.query(Paper).filter(
            Paper.fetched_date == today
        ).all()
        print(f"Total papers in database for today: {len(existing_papers)}")
    
    # Get personalized recommendations for all papers
    recommendations = get_personalized_recommendations(db, existing_papers)
    
    # Get all feedback for these papers
    paper_ids = [p.id for p in existing_papers]
    all_feedback = db.query(UserFeedback).filter(
        UserFeedback.paper_id.in_(paper_ids)
    ).all()
    
    # Create a mapping of paper_id -> list of feedback types
    feedback_map = {}
    for fb in all_feedback:
        if fb.paper_id not in feedback_map:
            feedback_map[fb.paper_id] = []
        feedback_map[fb.paper_id].append(fb.feedback_type)
    
    # Create list of papers with scores and feedback
    papers_with_scores = []
    for p in existing_papers:
        papers_with_scores.append({
            "id": p.id,
            "arxiv_id": p.arxiv_id,
            "title": p.title,
            "authors": p.authors,
            "abstract": p.abstract,
            "published_date": p.published_date.isoformat() if p.published_date else None,
            "categories": p.categories,
            "pdf_url": p.pdf_url,
            "relevance_score": recommendations.get(p.id, 0.5),
            "feedback": feedback_map.get(p.id, [])  # List of all feedback types
        })
    
    # Sort by relevance score (highest first)
    papers_with_scores.sort(key=lambda x: x['relevance_score'], reverse=True)
    
    # Pagination: return only the requested page
    total_papers = len(papers_with_scores)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_papers = papers_with_scores[start_idx:end_idx]
    
    return {
        "papers": paginated_papers,
        "date": today.isoformat(),
        "total_papers": total_papers,
        "displayed": len(paginated_papers),
        "page": page,
        "per_page": per_page,
        "total_pages": (total_papers + per_page - 1) // per_page  # Ceiling division
    }

@app.post("/api/feedback")
async def submit_feedback(feedback_data: dict, db: Session = Depends(get_db)):
    """Submit user feedback on a paper. Allows multiple feedback types (e.g., both like and save)"""
    
    paper_id = feedback_data.get("paper_id")
    feedback_type = feedback_data.get("type")  # 'like', 'dislike', 'save', 'skip'
    remove = feedback_data.get("remove", False)  # If True, remove this feedback type
    
    if not paper_id or not feedback_type:
        raise HTTPException(status_code=400, detail="Missing paper_id or type")
    
    # Check if this specific feedback type already exists for this paper
    existing = db.query(UserFeedback).filter(
        UserFeedback.paper_id == paper_id,
        UserFeedback.feedback_type == feedback_type
    ).first()
    
    if remove:
        # Remove this feedback type
        if existing:
            db.delete(existing)
            db.commit()
        return {"status": "success", "message": "Feedback removed"}
    else:
        # Add or update this feedback type (allows multiple types per paper)
        if existing:
            existing.updated_at = datetime.now()
        else:
            feedback = UserFeedback(
                paper_id=paper_id,
                feedback_type=feedback_type,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            db.add(feedback)
        
        db.commit()
        return {"status": "success", "message": "Feedback recorded"}

@app.get("/api/preferences")
async def get_preferences(db: Session = Depends(get_db)):
    """Get user preferences"""
    prefs = db.query(UserPreference).all()
    return {
        "preferences": [
            {
                "id": p.id,
                "key": p.key,
                "value": p.value,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None
            }
            for p in prefs
        ]
    }

@app.post("/api/preferences")
async def update_preferences(pref_data: dict, db: Session = Depends(get_db)):
    """Update user preferences"""
    
    for key, value in pref_data.items():
        existing = db.query(UserPreference).filter(
            UserPreference.key == key
        ).first()
        
        if existing:
            existing.value = str(value)
            existing.updated_at = datetime.now()
        else:
            pref = UserPreference(
                key=key,
                value=str(value),
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            db.add(pref)
    
    db.commit()
    return {"status": "success", "message": "Preferences updated"}

@app.get("/api/categories")
async def get_categories():
    """Get all available ArXiv categories"""
    return {
        "categories": ARXIV_CATEGORIES,
        "all_categories": ALL_CATEGORIES,
        "default_selected": DEFAULT_SELECTED
    }

@app.get("/api/categories/selected")
async def get_selected_categories(db: Session = Depends(get_db)):
    """Get user's selected categories"""
    categories_pref = db.query(UserPreference).filter(
        UserPreference.key == 'selected_categories'
    ).first()
    
    if categories_pref and categories_pref.value:
        selected = categories_pref.value.split(',')
    else:
        selected = DEFAULT_SELECTED
    
    return {"selected_categories": selected}

@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get user statistics"""
    
    total_feedback = db.query(UserFeedback).count()
    likes = db.query(UserFeedback).filter(UserFeedback.feedback_type == 'like').count()
    dislikes = db.query(UserFeedback).filter(UserFeedback.feedback_type == 'dislike').count()
    saved = db.query(UserFeedback).filter(UserFeedback.feedback_type == 'save').count()
    
    return {
        "total_feedback": total_feedback,
        "likes": likes,
        "dislikes": dislikes,
        "saved": saved
    }

@app.get("/api/papers/search")
async def search_papers(q: str = "", db: Session = Depends(get_db)):
    """Search papers by title, abstract, or authors"""
    if not q:
        return {"papers": []}
    
    search_term = f"%{q.lower()}%"
    papers = db.query(Paper).filter(
        (Paper.title.ilike(search_term)) |
        (Paper.abstract.ilike(search_term)) |
        (Paper.authors.ilike(search_term))
    ).order_by(Paper.published_date.desc()).limit(50).all()
    
    # Get relevance scores if available
    recommendations = get_personalized_recommendations(db, papers)
    
    return {
        "papers": [
            {
                "id": p.id,
                "arxiv_id": p.arxiv_id,
                "title": p.title,
                "authors": p.authors,
                "abstract": p.abstract,
                "published_date": p.published_date.isoformat() if p.published_date else None,
                "categories": p.categories,
                "pdf_url": p.pdf_url,
                "relevance_score": recommendations.get(p.id, 0.5),
                "fetched_date": p.fetched_date.isoformat() if p.fetched_date else None
            }
            for p in papers
        ]
    }

@app.get("/api/papers/saved")
async def get_saved_papers(db: Session = Depends(get_db)):
    """Get all saved papers"""
    saved_feedback = db.query(UserFeedback).filter(
        UserFeedback.feedback_type == 'save'
    ).order_by(UserFeedback.created_at.desc()).all()
    
    paper_ids = [f.paper_id for f in saved_feedback]
    papers = db.query(Paper).filter(Paper.id.in_(paper_ids)).all()
    
    # Create a mapping of paper_id to feedback for sorting
    feedback_map = {f.paper_id: f for f in saved_feedback}
    
    # Join with feedback to get save date
    saved_papers = []
    for paper in papers:
        feedback = feedback_map.get(paper.id)
        saved_papers.append({
            "id": paper.id,
            "arxiv_id": paper.arxiv_id,
            "title": paper.title,
            "authors": paper.authors,
            "abstract": paper.abstract,
            "published_date": paper.published_date.isoformat() if paper.published_date else None,
            "categories": paper.categories,
            "pdf_url": paper.pdf_url,
            "saved_date": feedback.created_at.isoformat() if feedback else None
        })
    
    # Sort by saved date (already sorted by feedback query)
    saved_papers.sort(key=lambda x: x['saved_date'] or '', reverse=True)
    
    return {"papers": saved_papers}

@app.get("/api/papers/saved/export")
async def export_saved_papers(format: str = "json", db: Session = Depends(get_db)):
    """Export saved papers in JSON or CSV format"""
    from fastapi.responses import Response
    import json
    import csv
    import io
    
    saved_feedback = db.query(UserFeedback).filter(
        UserFeedback.feedback_type == 'save'
    ).all()
    
    paper_ids = [f.paper_id for f in saved_feedback]
    papers = db.query(Paper).filter(Paper.id.in_(paper_ids)).all()
    
    # Get save dates
    paper_data = []
    for paper in papers:
        feedback = db.query(UserFeedback).filter(
            UserFeedback.paper_id == paper.id,
            UserFeedback.feedback_type == 'save'
        ).first()
        paper_data.append({
            "arxiv_id": paper.arxiv_id,
            "title": paper.title,
            "authors": paper.authors,
            "abstract": paper.abstract,
            "published_date": paper.published_date.isoformat() if paper.published_date else "",
            "categories": paper.categories or "",
            "pdf_url": paper.pdf_url,
            "arxiv_url": f"https://arxiv.org/abs/{paper.arxiv_id}",
            "saved_date": feedback.created_at.isoformat() if feedback else ""
        })
    
    # Sort by saved date
    paper_data.sort(key=lambda x: x['saved_date'], reverse=True)
    
    if format == "csv":
        output = io.StringIO()
        if paper_data:
            writer = csv.DictWriter(output, fieldnames=paper_data[0].keys())
            writer.writeheader()
            writer.writerows(paper_data)
        return Response(
            content=output.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=saved_papers.csv"}
        )
    else:  # JSON
        return Response(
            content=json.dumps(paper_data, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=saved_papers.json"}
        )

if __name__ == "__main__":
    import uvicorn
    # Note: reload=True requires running as: uvicorn main:app --reload
    # For direct python execution, we don't use reload
    uvicorn.run(app, host="0.0.0.0", port=8000)
