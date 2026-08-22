# CineMatch Movie Recommender

This project uses your uploaded `movie_list.pkl` and `similarity.pkl` files.

## 1. Install

```bash
pip install -r requirements.txt
```

## 2. Add your TMDB API key

Windows CMD:

```cmd
set TMDB_API_KEY=YOUR_TMDB_API_KEY
```

PowerShell:

```powershell
$env:TMDB_API_KEY="YOUR_TMDB_API_KEY"
```

The recommender still works without the key, but movie posters/details will use placeholders.

## 3. Run

```bash
python app.py
```

Then open:

http://127.0.0.1:5000

## What the UI does

- HTML/CSS/JavaScript frontend
- Live movie title suggestions while typing
- Searches the 4,806 movies in your dataset
- Uses your 4,806 × 4,806 cosine-similarity matrix
- Returns exactly the top 10 similar movies
- Gets current poster/overview/rating information from TMDB
- Responsive desktop/mobile design

## Important

Keep these files beside `app.py`:

- `movie_list.pkl`
- `similarity.pkl`
