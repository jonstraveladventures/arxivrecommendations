import feedparser
from datetime import datetime, timedelta
from typing import List, Dict

# AI-related ArXiv subfields
# For now, only cs.AI as requested
DEFAULT_CATEGORIES = [
    'cs.AI',      # Artificial Intelligence
]

def fetch_recent_papers(categories: List[str] = None, max_results: int = 2000, days_back: int = 3) -> List[Dict]:
    """
    Fetch recent papers from ArXiv for specified categories.
    Uses the official ArXiv API to fetch up to 2000 papers per category.
    
    Args:
        categories: List of ArXiv category codes (e.g., ['cs.AI', 'cs.LG'])
        max_results: Maximum number of papers to fetch per category (ArXiv API limit is 2000)
        days_back: How many days back to fetch papers from (default 3 to get more papers)
    
    Returns:
        List of paper dictionaries with metadata
    """
    if categories is None:
        categories = DEFAULT_CATEGORIES
    
    all_papers = []
    seen_ids = set()
    
    # Calculate date range for recent papers
    from datetime import date
    cutoff_date = date.today() - timedelta(days=days_back)
    
    # Fetch papers from each category using ArXiv API
    for category in categories:
        try:
            # ArXiv API URL - fetch up to 2000 papers (API maximum)
            # Get most recent papers (ArXiv API returns most recent by default when sorted by submittedDate)
            url = f"http://export.arxiv.org/api/query?search_query=cat:{category}&sortBy=submittedDate&sortOrder=descending&max_results={max_results}"
            
            feed = feedparser.parse(url)
            
            
            print(f"Fetching papers for {category}... Found {len(feed.entries)} entries")
            
            for entry in feed.entries:
                arxiv_id = entry.id.split('/')[-1]
                
                # Skip duplicates
                if arxiv_id in seen_ids:
                    continue
                seen_ids.add(arxiv_id)
                
                # Extract categories
                paper_categories = [tag.term for tag in entry.tags if 'scheme' in tag and tag.scheme == 'http://arxiv.org/schemas/atom'] or []
                
                # Parse published date
                published = None
                if hasattr(entry, 'published'):
                    try:
                        published = datetime.strptime(entry.published, '%Y-%m-%dT%H:%M:%SZ').date()
                    except:
                        pass
                
                # Get PDF URL
                pdf_url = None
                for link in entry.links:
                    if link.type == 'application/pdf':
                        pdf_url = link.href
                        break
                
                paper = {
                    'id': arxiv_id,
                    'title': entry.title.replace('\n', ' ').strip(),
                    'authors': [author.name for author in entry.authors] if hasattr(entry, 'authors') else [],
                    'summary': entry.summary.replace('\n', ' ').strip(),
                    'published': published,
                    'categories': paper_categories,
                    'pdf_url': pdf_url or entry.id.replace('abs', 'pdf') + '.pdf'
                }
                
                all_papers.append(paper)
        
        except Exception as e:
            print(f"Error fetching papers for category {category}: {e}")
            continue
    
    # Sort by published date (most recent first)
    all_papers.sort(key=lambda x: x['published'] or datetime.min.date(), reverse=True)
    
    # Return all papers - we'll rank and filter them in the API endpoint
    return all_papers
