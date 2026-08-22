const input = document.getElementById("movieInput");
const searchBtn = document.getElementById("searchBtn");
const suggestionsBox = document.getElementById("suggestions");
const statusBox = document.getElementById("status");
const resultsSection = document.getElementById("resultsSection");
const selectedMovie = document.getElementById("selectedMovie");
const moviesGrid = document.getElementById("moviesGrid");

let timer = null;

function escapeHtml(value) {
    const div = document.createElement("div");
    div.textContent = value ?? "";
    return div.innerHTML;
}

function showSuggestions(items) {
    if (!items.length) {
        suggestionsBox.classList.add("hidden");
        return;
    }

    suggestionsBox.innerHTML = items.map(title =>
        `<div class="suggestion" data-title="${escapeHtml(title)}">${escapeHtml(title)}</div>`
    ).join("");

    suggestionsBox.classList.remove("hidden");

    document.querySelectorAll(".suggestion").forEach(item => {
        item.addEventListener("click", () => {
            input.value = item.dataset.title;
            suggestionsBox.classList.add("hidden");
            getRecommendations();
        });
    });
}

input.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();

    if (!q) {
        suggestionsBox.classList.add("hidden");
        return;
    }

    timer = setTimeout(async () => {
        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
            const data = await response.json();
            showSuggestions(data);
        } catch {
            suggestionsBox.classList.add("hidden");
        }
    }, 180);
});

document.addEventListener("click", (event) => {
    if (!event.target.closest(".search-wrap")) {
        suggestionsBox.classList.add("hidden");
    }
});

input.addEventListener("keydown", event => {
    if (event.key === "Enter") {
        suggestionsBox.classList.add("hidden");
        getRecommendations();
    }
});

searchBtn.addEventListener("click", getRecommendations);

async function getRecommendations() {
    const title = input.value.trim();

    if (!title) {
        statusBox.textContent = "Type a movie name first.";
        return;
    }

    searchBtn.disabled = true;
    searchBtn.textContent = "Finding...";
    statusBox.textContent = "Finding the best matches...";
    resultsSection.classList.add("hidden");

    try {
        const response = await fetch(`/api/recommend?title=${encodeURIComponent(title)}`);
        const data = await response.json();

        if (!response.ok || !data.ok) {
            throw new Error(data.message || "Movie not found.");
        }

        selectedMovie.textContent = data.selected;
        renderMovies(data.recommendations);
        resultsSection.classList.remove("hidden");
        statusBox.textContent = `Showing 10 recommendations similar to "${data.selected}".`;

        resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) {
        statusBox.textContent = error.message;
    } finally {
        searchBtn.disabled = false;
        searchBtn.textContent = "Recommend";
    }
}

function renderMovies(movies) {
    moviesGrid.innerHTML = movies.map((movie, index) => {
        const rating = movie.rating !== null && movie.rating !== undefined
            ? `★ ${Number(movie.rating).toFixed(1)}`
            : "No rating";

        return `
            <article class="movie-card">
                <div class="poster">
                    <img src="${escapeHtml(movie.poster)}"
                         alt="${escapeHtml(movie.title)} poster"
                         loading="lazy"
                         onerror="this.src='https://via.placeholder.com/500x750?text=No+Poster'">
                    <div class="rank">#${index + 1}</div>
                </div>
                <div class="movie-info">
                    <h3 class="movie-title">${escapeHtml(movie.title)}</h3>
                    <div class="similarity">Similarity ${movie.score}%</div>
                    <div class="movie-meta">
                        ${escapeHtml(movie.year || "Year unavailable")} &nbsp; • &nbsp; ${rating}
                    </div>
                    <p class="overview">${escapeHtml(movie.overview)}</p>
                </div>
            </article>
        `;
    }).join("");
}
