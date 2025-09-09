// js/ui.js

// Get references to all the important DOM elements
const searchInput = document.getElementById('terminologySearch');
const searchButton = document.getElementById('searchButton');
const resultsContainer = document.getElementById('searchResults');
const resultsSpinner = document.getElementById('resultsSpinner');
const resultsSection = document.getElementById('resultsSection');
// ... other elements

/**
 * Renders the search results on the page.
 * @param {Object[]} results - The array of result objects from the API.
 */
export function displaySearchResults(results) {
    resultsContainer.innerHTML = ''; // Clear previous results
    if (!results || results.length === 0) {
        resultsContainer.innerHTML = `<div class="alert alert-warning">No results found.</div>`;
        return;
    }
    
    for (const item of results) {
        const systemClass = (item.system || '').replace(/\s+/g, '-').toLowerCase();
        const code = item.code || '';
        const display = item.display || '';
        const definition = item.definition || '';
        const resultCard = `
            <div class="card concept-card mb-3 border-${systemClass.includes('namaste') ? 'success' : 'primary'}">
              <div class="card-body">
                <div class="d-flex justify-content-between align-items-start">
                  <div>
                    <h5 class="card-title mb-1">${display}</h5>
                    <div class="text-muted small">System: <span class="badge bg-light text-dark">${item.system}</span> · Code: <strong>${code}</strong></div>
                  </div>
                  <div>
                    <button class="btn btn-sm btn-outline-secondary map-btn" data-code="${code}" data-system="${item.system}">
                      <i class="bi bi-shuffle"></i> Map
                    </button>
                  </div>
                </div>
                ${definition ? `<p class="card-text mt-2">${definition}</p>` : ''}
                <div class="mapping-result small text-muted d-none"></div>
              </div>
            </div>`;
        resultsContainer.insertAdjacentHTML('beforeend', resultCard);
    }
}

/**
 * Shows or hides the main loading spinner.
 * @param {boolean} isLoading - Whether to show the spinner.
 */
export function showLoading(isLoading) {
    if (isLoading) {
        resultsSection.classList.remove('d-none');
        resultsSpinner.style.display = 'inline-block';
    } else {
        resultsSpinner.style.display = 'none';
    }
}

// You would add more functions here like showToast(), setupEventListeners(), etc.
