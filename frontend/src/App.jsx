import React, { useState, useEffect } from 'react'
import './App.css'

const API_BASE = '/api'

function App() {
  const [papers, setPapers] = useState([])
  const [loading, setLoading] = useState(true)
  const [preferences, setPreferences] = useState({})
  const [showPreferences, setShowPreferences] = useState(false)
  const [stats, setStats] = useState(null)
  const [initialKeywords, setInitialKeywords] = useState('')
  const [view, setView] = useState('today') // 'today', 'search', 'saved'
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState([])
  const [savedPapers, setSavedPapers] = useState([])
  const [searchLoading, setSearchLoading] = useState(false)
  const [pagination, setPagination] = useState({ page: 1, per_page: 100, total_papers: 0, total_pages: 1 })
  const [loadingMore, setLoadingMore] = useState(false)
  const [categories, setCategories] = useState({})
  const [selectedCategories, setSelectedCategories] = useState([])
  const [allCategoriesList, setAllCategoriesList] = useState([])

  useEffect(() => {
    loadCategories()
    loadPreferences()
    loadStats()
    loadTodaysPapers()
  }, [])

  const loadCategories = async () => {
    try {
      const response = await fetch(`${API_BASE}/categories`)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      const data = await response.json()
      setCategories(data.categories || {})
      setAllCategoriesList(data.all_categories || [])
      
      // Load selected categories
      try {
        const selectedResponse = await fetch(`${API_BASE}/categories/selected`)
        if (selectedResponse.ok) {
          const selectedData = await selectedResponse.json()
          const selected = selectedData.selected_categories || data.default_selected || ['cs.AI']
          setSelectedCategories(selected)
          console.log('Loaded selected categories:', selected)
        } else {
          // Fallback to default
          const defaults = data.default_selected || ['cs.AI']
          setSelectedCategories(defaults)
          console.log('Using default categories:', defaults)
        }
      } catch (e) {
        // Fallback to default if selected endpoint fails
        const defaults = data.default_selected || ['cs.AI']
        setSelectedCategories(defaults)
        console.log('Error loading selected, using defaults:', defaults, e)
      }
    } catch (error) {
      console.error('Error loading categories:', error)
      // Set minimal defaults so UI doesn't break
      setSelectedCategories(['cs.AI'])
    }
  }

  const loadTodaysPapers = async (forceRefresh = false, page = 1) => {
    if (page === 1) {
      setLoading(true)
    } else {
      setLoadingMore(true)
    }
    try {
      // Add force_refresh parameter if needed
      const url = forceRefresh 
        ? `${API_BASE}/papers/today?force_refresh=true&page=${page}&per_page=100&t=${Date.now()}`
        : `${API_BASE}/papers/today?page=${page}&per_page=100&t=${Date.now()}`
      const response = await fetch(url)
      const data = await response.json()
      
      if (page === 1) {
        // First page - replace papers
        setPapers(data.papers)
      } else {
        // Subsequent pages - append papers
        setPapers([...papers, ...data.papers])
      }
      
      // Update pagination info
      setPagination({
        page: data.page || page,
        per_page: data.per_page || 100,
        total_papers: data.total_papers || 0,
        total_pages: data.total_pages || 1
      })
      
      // Store metadata if available
      if (data.total_papers) {
        console.log(`Fetched ${data.total_papers} total papers, displaying ${data.displayed || data.papers.length} (page ${page})`)
      }
    } catch (error) {
      console.error('Error loading papers:', error)
    } finally {
      setLoading(false)
      setLoadingMore(false)
    }
  }
  
  const loadMorePapers = () => {
    if (!loadingMore && pagination.page < pagination.total_pages) {
      loadTodaysPapers(false, pagination.page + 1)
    }
  }

  const loadPreferences = async () => {
    try {
      const response = await fetch(`${API_BASE}/preferences`)
      const data = await response.json()
      const prefs = {}
      data.preferences.forEach(p => {
        prefs[p.key] = p.value
      })
      setPreferences(prefs)
      if (prefs.keywords) {
        setInitialKeywords(prefs.keywords)
      }
      
      // Load selected categories - but don't override if already loaded from loadCategories
      if (!selectedCategories || selectedCategories.length === 0) {
        try {
          const selectedResponse = await fetch(`${API_BASE}/categories/selected`)
          const selectedData = await selectedResponse.json()
          if (selectedData.selected_categories && selectedData.selected_categories.length > 0) {
            setSelectedCategories(selectedData.selected_categories)
          }
        } catch (e) {
          // Will be handled by loadCategories
        }
      }
    } catch (error) {
      console.error('Error loading preferences:', error)
    }
  }

  const loadStats = async () => {
    try {
      const response = await fetch(`${API_BASE}/stats`)
      const data = await response.json()
      setStats(data)
    } catch (error) {
      console.error('Error loading stats:', error)
    }
  }

  const submitFeedback = async (paperId, type, remove = false) => {
    try {
      await fetch(`${API_BASE}/feedback`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          paper_id: paperId,
          type: type,
          remove: remove
        })
      })
      loadStats()
      
      // Update local state - handle multiple feedback types
      const updatePaperFeedback = (p) => {
        if (p.id === paperId) {
          const currentFeedback = Array.isArray(p.feedback) ? p.feedback : (p.userFeedback ? [p.userFeedback] : [])
          let newFeedback
          if (remove) {
            newFeedback = currentFeedback.filter(f => f !== type)
          } else {
            newFeedback = currentFeedback.includes(type) ? currentFeedback : [...currentFeedback, type]
          }
          return { ...p, feedback: newFeedback, userFeedback: newFeedback[0] || null }
        }
        return p
      }
      
      setPapers(papers.map(updatePaperFeedback))
      setSearchResults(searchResults.map(updatePaperFeedback))
      
      // If saved/unsaved, reload saved papers list
      if (type === 'save') {
        if (view === 'saved') {
          loadSavedPapers()
        }
      }
    } catch (error) {
      console.error('Error submitting feedback:', error)
    }
  }

  const savePreferences = async () => {
    try {
      await fetch(`${API_BASE}/preferences`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          keywords: initialKeywords,
          selected_categories: selectedCategories.join(',')
        })
      })
      setShowPreferences(false)
      loadPreferences()
      // Reload papers with new categories - force refresh
      setPagination({ page: 1, per_page: 100, total_papers: 0, total_pages: 1 })
      loadTodaysPapers(true, 1)
    } catch (error) {
      console.error('Error saving preferences:', error)
    }
  }

  const toggleCategory = (categoryCode) => {
    setSelectedCategories(prev => {
      if (prev.includes(categoryCode)) {
        return prev.filter(c => c !== categoryCode)
      } else {
        return [...prev, categoryCode]
      }
    })
  }

  const getRelevanceColor = (score) => {
    if (score >= 0.7) return '#10b981' // green
    if (score >= 0.5) return '#f59e0b' // yellow
    return '#6b7280' // gray
  }

  const handleSearch = async (query) => {
    if (!query.trim()) {
      setSearchResults([])
      return
    }
    setSearchLoading(true)
    try {
      const response = await fetch(`${API_BASE}/papers/search?q=${encodeURIComponent(query)}`)
      const data = await response.json()
      const sorted = data.papers.sort((a, b) => b.relevance_score - a.relevance_score)
      setSearchResults(sorted)
    } catch (error) {
      console.error('Error searching papers:', error)
      setSearchResults([])
    } finally {
      setSearchLoading(false)
    }
  }

  const loadSavedPapers = async () => {
    try {
      const response = await fetch(`${API_BASE}/papers/saved`)
      const data = await response.json()
      setSavedPapers(data.papers)
    } catch (error) {
      console.error('Error loading saved papers:', error)
    }
  }

  const exportSavedPapers = async (format) => {
    try {
      const response = await fetch(`${API_BASE}/papers/saved/export?format=${format}`)
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `saved_papers.${format}`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
    } catch (error) {
      console.error('Error exporting papers:', error)
      alert('Error exporting papers. Please try again.')
    }
  }

  useEffect(() => {
    if (view === 'saved') {
      loadSavedPapers()
    }
  }, [view])

  return (
    <div className="app">
      <header className="header">
        <h1>📚 ArXiv Paper Recommender</h1>
        <p className="subtitle">Personalized daily paper suggestions based on your interests</p>
        <div className="header-actions">
          <button 
            className={`btn btn-secondary ${view === 'today' ? 'active' : ''}`}
            onClick={() => setView('today')}
          >
            📅 Today's Papers
          </button>
          <button 
            className={`btn btn-secondary ${view === 'search' ? 'active' : ''}`}
            onClick={() => setView('search')}
          >
            🔍 Search
          </button>
          <button 
            className={`btn btn-secondary ${view === 'saved' ? 'active' : ''}`}
            onClick={() => setView('saved')}
          >
            💾 Saved Papers
          </button>
          <button 
            className="btn btn-secondary"
            onClick={() => setShowPreferences(!showPreferences)}
          >
            {showPreferences ? 'Hide' : '⚙️'} Preferences
          </button>
          <button 
            className="btn btn-secondary"
            onClick={() => {
              // Force refresh: clears today's papers and fetches fresh ones
              setPagination({ page: 1, per_page: 100, total_papers: 0, total_pages: 1 })
              loadTodaysPapers(true, 1)
            }}
            title="Force Refresh: Clears today's papers and fetches fresh ones from ArXiv"
          >
            🔄 Force Refresh
          </button>
        </div>
      </header>

      {showPreferences && (
        <div className="preferences-panel">
          <h2>Your Preferences</h2>
          
          <div className="preference-item">
            <label>
              Keywords (comma-separated):
              <input
                type="text"
                value={initialKeywords}
                onChange={(e) => setInitialKeywords(e.target.value)}
                placeholder="e.g., transformer, attention, neural network"
                className="input"
              />
            </label>
          </div>

          <div className="preference-item">
            <label>
              <strong>Select ArXiv Categories:</strong>
              {Object.keys(categories).length === 0 ? (
                <div className="loading-categories">Loading categories...</div>
              ) : (
                <div className="category-selector">
                  {Object.entries(categories).map(([subject, subjectCategories]) => (
                    <div key={subject} className="category-group">
                      <h3 className="category-subject">{subject}</h3>
                      <div className="category-checkboxes">
                        {Object.entries(subjectCategories).map(([code, name]) => (
                          <label key={code} className="category-checkbox">
                            <input
                              type="checkbox"
                              checked={selectedCategories.includes(code)}
                              onChange={() => toggleCategory(code)}
                            />
                            <span className="category-code">{code}</span>
                            <span className="category-name">{name}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </label>
          </div>

          <div className="preference-actions">
            <button className="btn btn-primary" onClick={savePreferences}>
              Save Preferences
            </button>
            <span className="selected-count">
              {selectedCategories.length} category{selectedCategories.length !== 1 ? 'ies' : 'y'} selected
            </span>
          </div>
        </div>
      )}

      {stats && (
        <div className="stats">
          <div className="stat-item">
            <span className="stat-label">Total Feedback:</span>
            <span className="stat-value">{stats.total_feedback}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Liked:</span>
            <span className="stat-value">{stats.likes}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Disliked:</span>
            <span className="stat-value">{stats.dislikes}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">Saved:</span>
            <span className="stat-value">{stats.saved}</span>
          </div>
        </div>
      )}

      {view === 'search' && (
        <div className="search-section">
          <div className="search-bar">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value)
                handleSearch(e.target.value)
              }}
              placeholder="Search papers by title, abstract, or authors..."
              className="search-input"
            />
          </div>
          {searchLoading ? (
            <div className="loading">Searching...</div>
          ) : searchResults.length === 0 && searchQuery ? (
            <div className="empty-state">
              <p>No papers found matching "{searchQuery}"</p>
            </div>
          ) : searchResults.length > 0 ? (
            <div className="papers-list">
              {searchResults.map((paper) => (
                <PaperCard
                  key={paper.id}
                  paper={paper}
                  onFeedback={submitFeedback}
                  relevanceColor={getRelevanceColor(paper.relevance_score)}
                />
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <p>Enter a search query to find papers</p>
            </div>
          )}
        </div>
      )}

      {view === 'saved' && (
        <div className="saved-section">
          <div className="saved-header">
            <h2>Saved Papers ({savedPapers.length})</h2>
            <div className="export-buttons">
              <button 
                className="btn btn-primary"
                onClick={() => exportSavedPapers('json')}
                disabled={savedPapers.length === 0}
              >
                📥 Export JSON
              </button>
              <button 
                className="btn btn-primary"
                onClick={() => exportSavedPapers('csv')}
                disabled={savedPapers.length === 0}
              >
                📥 Export CSV
              </button>
              <button 
                className="btn btn-secondary"
                onClick={loadSavedPapers}
              >
                🔄 Refresh
              </button>
            </div>
          </div>
          {savedPapers.length === 0 ? (
            <div className="empty-state">
              <p>No saved papers yet. Save papers you want to read later!</p>
            </div>
          ) : (
            <div className="papers-list">
              {savedPapers.map((paper) => (
                <PaperCard
                  key={paper.id}
                  paper={paper}
                  onFeedback={submitFeedback}
                  relevanceColor={getRelevanceColor(0.8)}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {view === 'today' && (
        <main className="main-content">
          {loading ? (
            <div className="loading">Loading papers...</div>
          ) : papers.length === 0 ? (
            <div className="empty-state">
              <p>No papers found for today. Try refreshing or check back later!</p>
            </div>
          ) : (
            <>
              <div className="papers-count">
                <p>Showing {papers.length} of {pagination.total_papers} papers from last 24 hours (cs.AI), ranked by relevance to your interests</p>
                {pagination.page < pagination.total_pages && (
                  <p className="pagination-info">Page {pagination.page} of {pagination.total_pages}</p>
                )}
              </div>
              <div className="papers-list">
                {papers.map((paper) => (
                  <PaperCard
                    key={paper.id}
                    paper={paper}
                    onFeedback={submitFeedback}
                    relevanceColor={getRelevanceColor(paper.relevance_score)}
                  />
                ))}
              </div>
              {pagination.page < pagination.total_pages && (
                <div className="load-more-container">
                  <button 
                    className="btn btn-primary"
                    onClick={loadMorePapers}
                    disabled={loadingMore}
                  >
                    {loadingMore ? 'Loading...' : `Load More (${pagination.total_papers - papers.length} remaining)`}
                  </button>
                </div>
              )}
            </>
          )}
        </main>
      )}
    </div>
  )
}

function PaperCard({ paper, onFeedback, relevanceColor }) {
  const [expanded, setExpanded] = useState(false)

  return (
    <div className="paper-card">
      <div className="paper-header">
        <div className="paper-title-row">
          <h3 className="paper-title" onClick={() => setExpanded(!expanded)}>
            {paper.title}
          </h3>
          <div 
            className="relevance-badge"
            style={{ backgroundColor: relevanceColor }}
            title={`Relevance: ${(paper.relevance_score * 100).toFixed(0)}%`}
          >
            {(paper.relevance_score * 100).toFixed(0)}%
          </div>
        </div>
        <div className="paper-meta">
          <span className="paper-authors">{paper.authors}</span>
          {paper.categories && (
            <span className="paper-categories">
              {paper.categories.split(',').slice(0, 3).join(', ')}
            </span>
          )}
          {paper.published_date && (
            <span className="paper-date">
              {new Date(paper.published_date).toLocaleDateString()}
            </span>
          )}
        </div>
      </div>

      {expanded && (
        <div className="paper-details">
          <div className="paper-abstract">
            <strong>Abstract:</strong>
            <p>{paper.abstract}</p>
          </div>
          <div className="paper-actions">
            <a 
              href={paper.pdf_url} 
              target="_blank" 
              rel="noopener noreferrer"
              className="btn btn-link"
            >
              📄 View PDF
            </a>
            <a 
              href={`https://arxiv.org/abs/${paper.arxiv_id}`}
              target="_blank"
              rel="noopener noreferrer"
              className="btn btn-link"
            >
              🔗 ArXiv Page
            </a>
          </div>
        </div>
      )}

      <div className="paper-feedback">
        {(() => {
          const feedback = Array.isArray(paper.feedback) ? paper.feedback : (paper.userFeedback ? [paper.userFeedback] : [])
          const hasLike = feedback.includes('like')
          const hasDislike = feedback.includes('dislike')
          const hasSave = feedback.includes('save')
          const hasSkip = feedback.includes('skip')
          
          return (
            <>
              <button
                className={`feedback-btn ${hasLike ? 'active' : ''}`}
                onClick={() => onFeedback(paper.id, 'like', hasLike)}
                title="Like: Improves recommendations for similar papers"
              >
                👍 Like
              </button>
              <button
                className={`feedback-btn ${hasDislike ? 'active' : ''}`}
                onClick={() => onFeedback(paper.id, 'dislike', hasDislike)}
                title="Dislike: Reduces similar papers in future recommendations"
              >
                👎 Dislike
              </button>
              <button
                className={`feedback-btn ${hasSave ? 'active' : ''}`}
                onClick={() => onFeedback(paper.id, 'save', hasSave)}
                title="Save: Bookmark to read later (doesn't affect recommendations)"
              >
                💾 Save
              </button>
              <button
                className={`feedback-btn ${hasSkip ? 'active' : ''}`}
                onClick={() => onFeedback(paper.id, 'skip', hasSkip)}
                title="Skip: No opinion, just move on"
              >
                ⏭️ Skip
              </button>
            </>
          )
        })()}
      </div>
    </div>
  )
}

export default App
