import os
import pickle
from difflib import get_close_matches

import requests
from flask import Flask, jsonify, render_template, request


app = Flask(__name__)


# ============================================================
# LOAD YOUR EXISTING MODEL
# ============================================================

with open("movie_list.pkl", "rb") as f:
    movies = pickle.load(f)

with open("similarity.pkl", "rb") as f:
    similarity = pickle.load(f)


# ============================================================
# OMDb CONFIGURATION
# ============================================================

OMDB_API_KEY = os.getenv("OMDB_API_KEY", "").strip()

OMDB_BASE = "https://www.omdbapi.com/"


# ============================================================
# SIMPLE CACHE
# ============================================================

# Avoid requesting the same movie repeatedly
poster_cache = {}


# ============================================================
# FIND MOVIE INDEX
# ============================================================

def find_movie_index(title):

    if not title:
        return None

    query = str(title).strip().lower()

    titles = movies["title"].astype(str).tolist()

    lower_titles = [
        t.lower()
        for t in titles
    ]

    # Exact match
    if query in lower_titles:
        return lower_titles.index(query)

    # Close match
    matches = get_close_matches(
        query,
        lower_titles,
        n=1,
        cutoff=0.45
    )

    if matches:
        return lower_titles.index(matches[0])

    # Contains match
    contains = [
        i
        for i, t in enumerate(lower_titles)
        if query in t
    ]

    return contains[0] if contains else None


# ============================================================
# OMDb API REQUEST
# ============================================================

def omdb_get(params):

    if not OMDB_API_KEY:

        print("ERROR: OMDB_API_KEY is not configured.")

        return None

    params = dict(params)

    params["apikey"] = OMDB_API_KEY

    try:

        response = requests.get(
            OMDB_BASE,
            params=params,
            timeout=8
        )

        response.raise_for_status()

        data = response.json()

        if data.get("Response") == "False":

            print(
                "OMDb error:",
                data.get("Error")
            )

            return None

        return data

    except requests.RequestException as e:

        print(
            "OMDb request error:",
            e
        )

        return None


# ============================================================
# GET POSTER + MOVIE DETAILS
# ============================================================

def poster_for_title(title):

    cache_key = title.lower().strip()

    # --------------------------------------------------------
    # Check cache
    # --------------------------------------------------------

    if cache_key in poster_cache:

        return poster_cache[cache_key]

    # --------------------------------------------------------
    # Request OMDb
    # --------------------------------------------------------

    data = omdb_get({
        "t": title,
        "type": "movie",
        "plot": "short"
    })

    # --------------------------------------------------------
    # OMDb failed
    # --------------------------------------------------------

    if not data:

        result = {

            "poster":
                "https://via.placeholder.com/"
                "500x750?text=No+Poster",

            "overview":
                "No movie details are available.",

            "year": "",

            "rating": None
        }

        poster_cache[cache_key] = result

        return result

    # --------------------------------------------------------
    # Poster
    # --------------------------------------------------------

    poster = data.get("Poster")

    if not poster or poster == "N/A":

        poster = (
            "https://via.placeholder.com/"
            "500x750?text=No+Poster"
        )

    # --------------------------------------------------------
    # Year
    # --------------------------------------------------------

    year = data.get("Year") or ""

    # --------------------------------------------------------
    # IMDb rating
    # --------------------------------------------------------

    rating = data.get("imdbRating")

    if rating in (None, "", "N/A"):

        rating = None

    else:

        try:

            rating = float(rating)

        except (
            ValueError,
            TypeError
        ):

            rating = None

    # --------------------------------------------------------
    # Build result
    # --------------------------------------------------------

    result = {

        "poster": poster,

        "overview":
            data.get("Plot")
            or "No overview available.",

        "year": year,

        "rating": rating
    }

    # Save in cache
    poster_cache[cache_key] = result

    return result


# ============================================================
# BUILD TOP 10 RECOMMENDATIONS
# ============================================================

def build_recommendations(index, limit=10):

    distances = list(
        enumerate(similarity[index])
    )

    # Highest similarity first
    distances = sorted(
        distances,
        key=lambda x: x[1],
        reverse=True
    )

    result = []

    seen = set()

    for movie_index, score in distances:

        # Skip selected movie
        if movie_index == index:
            continue

        title = str(
            movies.iloc[movie_index]["title"]
        )

        # Remove duplicates
        key = title.lower()

        if key in seen:
            continue

        seen.add(key)

        # ----------------------------------------------------
        # Get poster/details from OMDb
        # ----------------------------------------------------

        info = poster_for_title(title)

        result.append({

            "title": title,

            "score": round(
                float(score) * 100,
                1
            ),

            **info
        })

        # Top 10
        if len(result) >= limit:
            break

    return result


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def home():

    return render_template(
        "index.html"
    )


# ============================================================
# SEARCH MOVIES
# ============================================================

@app.get("/api/search")
def search_movies():

    q = request.args.get(
        "q",
        ""
    ).strip().lower()

    if not q:
        return jsonify([])

    titles = movies["title"].astype(str).tolist()

    # Titles starting with query
    starts = [
        t
        for t in titles
        if t.lower().startswith(q)
    ]

    # Titles containing query
    contains = [
        t
        for t in titles
        if q in t.lower()
        and t not in starts
    ]

    return jsonify(
        (starts + contains)[:8]
    )


# ============================================================
# RECOMMENDATION API
# ============================================================

@app.get("/api/recommend")
def recommend():

    title = request.args.get(
        "title",
        ""
    ).strip()

    # Find movie
    index = find_movie_index(title)

    if index is None:

        return jsonify({

            "ok": False,

            "message":
                f'Movie "{title}" was not found '
                'in the dataset.'

        }), 404

    # Actual title in dataset
    selected_title = str(
        movies.iloc[index]["title"]
    )

    # Generate Top 10
    recommendations = build_recommendations(
        index,
        10
    )

    return jsonify({

        "ok": True,

        "selected":
            selected_title,

        "recommendations":
            recommendations
    })


# ============================================================
# START FLASK
# ============================================================

if __name__ == "__main__":

    app.run(

        host="0.0.0.0",

        port=int(
            os.getenv(
                "PORT",
                5000
            )
        ),

        debug=False
    )