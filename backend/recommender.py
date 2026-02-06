from sqlalchemy.orm import Session
from typing import List, Dict
from models import Paper, UserFeedback, UserPreference
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from collections import defaultdict

def get_user_keywords(db: Session) -> List[str]:
    """Extract user's preferred keywords from preferences and feedback"""
    keywords = []
    
    # Get explicit keywords from preferences
    keyword_pref = db.query(UserPreference).filter(
        UserPreference.key == 'keywords'
    ).first()
    if keyword_pref and keyword_pref.value:
        keywords.extend(keyword_pref.value.split(','))
    
    # Extract keywords from liked papers
    liked_papers = db.query(Paper).join(UserFeedback).filter(
        UserFeedback.feedback_type == 'like'
    ).all()
    
    for paper in liked_papers:
        # Extract important words from title and abstract
        text = f"{paper.title} {paper.abstract}"
        words = text.lower().split()
        # Filter out common stop words and short words
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'we', 'you', 'they', 'it', 'he', 'she', 'from', 'as', 'we', 'our', 'their', 'its'}
        important_words = [w for w in words if len(w) > 4 and w not in stop_words]
        keywords.extend(important_words[:10])  # Top 10 words per liked paper
    
    return list(set(keywords))  # Remove duplicates

def get_user_categories(db: Session) -> List[str]:
    """Get user's preferred categories from feedback"""
    liked_papers = db.query(Paper).join(UserFeedback).filter(
        UserFeedback.feedback_type == 'like'
    ).all()
    
    category_counts = defaultdict(int)
    for paper in liked_papers:
        if paper.categories:
            for cat in paper.categories.split(','):
                category_counts[cat.strip()] += 1
    
    # Return top categories
    sorted_cats = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)
    return [cat for cat, count in sorted_cats[:5]]

def get_personalized_recommendations(db: Session, papers: List[Paper]) -> Dict[int, float]:
    """
    Generate personalized relevance scores for papers based on user feedback.
    
    Returns:
        Dictionary mapping paper_id to relevance_score (0.0 to 1.0)
    """
    if not papers:
        return {}
    
    # Get user preferences
    user_keywords = get_user_keywords(db)
    user_categories = get_user_categories(db)
    
    # Get feedback history
    feedback = db.query(UserFeedback).all()
    feedback_dict = {f.paper_id: f.feedback_type for f in feedback}
    
    # If no feedback yet, return default scores
    if not feedback:
        return {p.id: 0.5 for p in papers}
    
    # Build feature vectors for papers
    paper_texts = []
    paper_ids = []
    
    for paper in papers:
        text = f"{paper.title} {paper.abstract}"
        paper_texts.append(text)
        paper_ids.append(paper.id)
    
    # Use TF-IDF to vectorize papers
    vectorizer = TfidfVectorizer(max_features=100, stop_words='english')
    try:
        paper_vectors = vectorizer.fit_transform(paper_texts)
    except:
        # Fallback if vectorization fails
        return {p.id: 0.5 for p in papers}
    
    # Build a "user profile" from liked papers
    liked_papers = db.query(Paper).join(UserFeedback).filter(
        UserFeedback.feedback_type == 'like'
    ).all()
    
    if liked_papers:
        liked_texts = [f"{p.title} {p.abstract}" for p in liked_papers]
        try:
            liked_vectors = vectorizer.transform(liked_texts)
            user_profile = np.mean(liked_vectors.toarray(), axis=0)
        except:
            user_profile = None
    else:
        user_profile = None
    
    # Calculate relevance scores
    scores = {}
    for i, paper in enumerate(papers):
        score = 0.5  # Base score
        
        # Category match bonus - REMOVED as requested
        # (Category matching is no longer used in scoring)
        
        # Keyword match bonus
        paper_text_lower = f"{paper.title} {paper.abstract}".lower()
        keyword_matches = sum(1 for kw in user_keywords if kw.lower() in paper_text_lower)
        if keyword_matches > 0:
            score += min(0.3, keyword_matches * 0.05)
        
        # Semantic similarity to liked papers
        if user_profile is not None:
            try:
                paper_vector = paper_vectors[i].toarray()[0]
                similarity = cosine_similarity([user_profile], [paper_vector])[0][0]
                score += similarity * 0.3
            except:
                pass
        
        # Penalty for disliked papers (if similar)
        disliked_papers = db.query(Paper).join(UserFeedback).filter(
            UserFeedback.feedback_type == 'dislike'
        ).all()
        if disliked_papers:
            disliked_texts = [f"{p.title} {p.abstract}" for p in disliked_papers]
            try:
                disliked_vectors = vectorizer.transform(disliked_texts)
                disliked_profile = np.mean(disliked_vectors.toarray(), axis=0)
                paper_vector = paper_vectors[i].toarray()[0]
                similarity = cosine_similarity([disliked_profile], [paper_vector])[0][0]
                score -= similarity * 0.2  # Penalty for similarity to disliked papers
            except:
                pass
        
        # Normalize score to 0-1 range
        score = max(0.0, min(1.0, score))
        scores[paper.id] = score
    
    # Sort by score and adjust
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    
    # Apply ranking boost (top papers get slight boost)
    final_scores = {}
    for rank, (paper_id, score) in enumerate(sorted_scores):
        boost = (len(sorted_scores) - rank) / len(sorted_scores) * 0.1
        final_scores[paper_id] = min(1.0, score + boost)
    
    return final_scores
