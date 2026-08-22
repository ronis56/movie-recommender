import os
import pickle
from difflib import get_close_matches
from dotenv import load_dotenv
import requests
from flask import Flask, jsonify, render_template, request

load_dotenv()

app = Flask(__name__)


# ============================================================
# LOAD EXISTING MODEL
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

poster_cache = {}


# ============================================================
# FIND MOVIE INDEX
# ============================================================

def find_movie_index(title):
    """Find the closest movie title in the existing dataset."""

    if not title:
        return None

    query = str(title).strip().lower()

    titles = movies["title"].astype(str).tolist()

    lower_titles = [t.lower() for t in titles]

    # --------------------------------------------------------
    # Exact match
    # --------------------------------------------------------

    if query in lower_titles:
        return lower_titles.index(query)

    # --------------------------------------------------------
    # Close/fuzzy match
    # --------------------------------------------------------

    matches = get_close_matches(
        query,
        lower_titles,
        n=1,
        cutoff=0.45
    )

    if matches:
        return lower_titles.index(matches[0])

    # --------------------------------------------------------
    # Contains match
    # --------------------------------------------------------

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
    """
    Send a request to OMDb.

    Example:
        omdb_get({
            "t": "Inception",
            "type": "movie"
        })
    """

    if not OMDB_API_KEY:
        print("ERROR: OMDB_API_KEY is not configured.")
        return None

    params = dict(params)

    # Add API key
    params["apikey"] = OMDB_API_KEY

    try:

        response = requests.get(
            OMDB_BASE,
            params=params,
            timeout=10
        )

        print("OMDb status:", response.status_code)

        response.raise_for_status()

        data = response.json()

        print("OMDb response:", data)

        # OMDb itself can return HTTP 200 with Response=False
        if data.get("Response") == "False":

            print(
                "OMDb error:",
                data.get("Error", "Unknown error")
            )

            return None

        return data

    except requests.RequestException as e:

        print(
            "OMDb request error:",
            e
        )

        return None

    except ValueError as e:

        print(
            "OMDb JSON error:",
            e
        )

        return None


# ============================================================
# GET POSTER + MOVIE DETAILS
# ============================================================

def poster_for_title(title):
    """
    Get poster and movie details from OMDb.
    """

    cache_key = str(title).lower().strip()

    # --------------------------------------------------------
    # Check cache
    # --------------------------------------------------------

    if cache_key in poster_cache:
        return poster_cache[cache_key]

    # --------------------------------------------------------
    # Default result
    # --------------------------------------------------------

    result = {
        "poster": "https://via.placeholder.com/500x750?text=No+Poster",
        "overview": "No movie details are available.",
        "year": "",
        "rating": None
    }

    # --------------------------------------------------------
    # Check API key
    # --------------------------------------------------------

    if not OMDB_API_KEY:

        print(
            "ERROR: OMDB_API_KEY is missing."
        )

        poster_cache[cache_key] = result

        return result

    # --------------------------------------------------------
    # Request OMDb
    # --------------------------------------------------------

    data = omdb_get({
        "t": title,
        "type": "movie",
        "plot": "short"
    })

    # --------------------------------------------------------
    # API failed
    # --------------------------------------------------------

    if not data:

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
    # Overview
    # --------------------------------------------------------

    overview = data.get("Plot")

    if not overview or overview == "N/A":

        overview = "No overview available."

    # --------------------------------------------------------
    # Final result
    # --------------------------------------------------------

    result = {
        "poster": poster,
        "overview": overview,
        "year": year,
        "rating": rating
    }

    # --------------------------------------------------------
    # Save to cache
    # --------------------------------------------------------

    poster_cache[cache_key] = result

    return result


# ============================================================
# BUILD TOP 10 RECOMMENDATIONS
# ============================================================

def build_recommendations(index, limit=10):
    """
    Get the most similar movies using the EXISTING
    similarity matrix.
    """

    distances = list(
        enumerate(similarity[index])
    )

    # --------------------------------------------------------
    # Sort highest similarity first
    # --------------------------------------------------------

    distances = sorted(
        distances,
        key=lambda x: x[1],
        reverse=True
    )

    result = []

    seen = set()

    # --------------------------------------------------------
    # Process movies
    # --------------------------------------------------------

    for movie_index, score in distances:

        # Skip selected movie
        if movie_index == index:
            continue

        title = str(
            movies.iloc[movie_index]["title"]
        )

        # Remove duplicate titles
        key = title.lower().strip()

        if key in seen:
            continue

        seen.add(key)

        # ----------------------------------------------------
        # Get poster/details from OMDb
        # ----------------------------------------------------

        info = poster_for_title(title)

        # ----------------------------------------------------
        # Add recommendation
        # ----------------------------------------------------

        result.append({

            "title": title,

            "score": round(
                float(score) * 100,
                1
            ),

            **info

        })

        # ----------------------------------------------------
        # Stop after TOP 10
        # ----------------------------------------------------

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

    # --------------------------------------------------------
    # Titles starting with query
    # --------------------------------------------------------

    starts = [
        t
        for t in titles
        if t.lower().startswith(q)
    ]

    # --------------------------------------------------------
    # Titles containing query
    # --------------------------------------------------------

    contains = [
        t
        for t in titles
        if q in t.lower()
        and t not in starts
    ]

    # --------------------------------------------------------
    # Return maximum 8 suggestions
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Validate title
    # --------------------------------------------------------

    if not title:

        return jsonify({
            "ok": False,
            "message": "Please enter a movie title."
        }), 400

    # --------------------------------------------------------
    # Find movie in YOUR DATASET
    # --------------------------------------------------------

    index = find_movie_index(title)

    if index is None:

        return jsonify({

            "ok": False,

            "message":
                f'Movie "{title}" was not found '
                "in the dataset."

        }), 404

    # --------------------------------------------------------
    # Get actual title from dataset
    # --------------------------------------------------------

    selected_title = str(
        movies.iloc[index]["title"]
    )

    # --------------------------------------------------------
    # Generate recommendations
    # --------------------------------------------------------

    recommendations = build_recommendations(
        index,
        10
    )

    # --------------------------------------------------------
    # Return JSON
    # --------------------------------------------------------

    return jsonify({

        "ok": True,

        "selected": selected_title,

        "recommendations": recommendations

    })


# ============================================================
# API KEY TEST ROUTE
# ============================================================

@app.get("/api/test-omdb")
def test_omdb():

    """
    Test OMDb independently.

    Open:
        http://127.0.0.1:5000/api/test-omdb
    """

    if not OMDB_API_KEY:

        return jsonify({

            "ok": False,

            "message":
                "OMDB_API_KEY is not configured."

        }), 500

    data = omdb_get({

        "t": "Inception",

        "type": "movie",

        "plot": "short"

    })

    if not data:

        return jsonify({

            "ok": False,

            "message":
                "OMDb request failed."

        }), 500

    return jsonify({

        "ok": True,

        "title": data.get("Title"),

        "year": data.get("Year"),

        "poster": data.get("Poster"),

        "rating": data.get("imdbRating"),

        "overview": data.get("Plot")

    })


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health():

    return jsonify({

        "status": "ok",

        "model_loaded": True,

        "omdb_configured": bool(
            OMDB_API_KEY
        )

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