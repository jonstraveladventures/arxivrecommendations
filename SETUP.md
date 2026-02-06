# Setup Instructions

## Quick Start

### 1. Install Dependencies

**Backend (Python):**
```bash
pip install -r requirements.txt
```

**Frontend (Node.js):**
```bash
cd frontend
npm install
cd ..
```

### 2. Start the Application

**Terminal 1 - Backend:**
```bash
cd backend
python main.py
```
The backend will run on `http://localhost:8000`

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```
The frontend will run on `http://localhost:3000`

### 3. Open in Browser

Navigate to `http://localhost:3000` in your web browser.

## Troubleshooting

### Frontend won't load (localhost:3000)

1. **Check if frontend dependencies are installed:**
   ```bash
   cd frontend
   npm install
   ```

2. **Check if the dev server is running:**
   - You should see output like: `VITE v5.x.x  ready in xxx ms`
   - Make sure port 3000 is not already in use

3. **Check if backend is running:**
   - Backend must be running on port 8000 for the frontend to work
   - Test backend: `curl http://localhost:8000/api/health`

4. **Clear browser cache:**
   - Try hard refresh: Cmd+Shift+R (Mac) or Ctrl+Shift+R (Windows/Linux)

5. **Check browser console:**
   - Open Developer Tools (F12) and check for errors

### Backend won't start

1. **Check Python version:**
   ```bash
   python --version  # Should be 3.8+
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Check if port 8000 is available:**
   ```bash
   lsof -i :8000  # Mac/Linux
   ```

### Database issues

- The database is created automatically on first run
- If you need to reset: delete `backend/arxiv_recommender.db`

## Features

- **Today's Papers**: View 20 personalized paper recommendations daily
- **Search**: Search all papers in the database by title, abstract, or authors
- **Saved Papers**: View and export papers you've saved
- **Export**: Export saved papers as JSON or CSV

## Configuration

### Change ArXiv Categories

Edit `backend/arxiv_fetcher.py` and modify `DEFAULT_CATEGORIES`.

### Change Number of Papers

Edit `backend/arxiv_fetcher.py` and change the return limit in `fetch_recent_papers()`.
