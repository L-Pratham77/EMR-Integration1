// js/main.js

import { searchTerminology, getMappings } from './api.js';
import { displaySearchResults, showLoading } from './ui.js';

// Get references to interactive elements from the DOM
const searchButton = document.getElementById('searchButton');
const searchInput = document.getElementById('terminologySearch');
const namasteCheck = document.getElementById('namasteCheck');
const tm2Check = document.getElementById('tm2Check');
const biomedicineCheck = document.getElementById('biomedicineCheck');

async function handleSearch() {
    const query = searchInput.value.trim();
    if (!query) return;

    // Determine which systems are selected
    const systems = [];
    if (namasteCheck.checked) systems.push('NAMASTE');
    if (tm2Check.checked) systems.push('ICD-11 TM2');
    if (biomedicineCheck.checked) systems.push('ICD-11');

    showLoading(true);
    try {
        const results = await searchTerminology(query, systems);
        displaySearchResults(results);
        // Wire mapping buttons
        document.querySelectorAll('.map-btn').forEach(btn => {
            btn.addEventListener('click', async () => {
                const code = btn.getAttribute('data-code');
                const system = btn.getAttribute('data-system');
                const target = system === 'NAMASTE' ? 'ICD-11 TM2' : 'NAMASTE';
                const card = btn.closest('.card');
                const resultEl = card.querySelector('.mapping-result');
                resultEl.classList.remove('d-none');
                resultEl.textContent = 'Translating...';
                try {
                    const mapping = await getMappings(code, system);
                    resultEl.textContent = `Mapped to ${mapping.target.system}: ${mapping.target.code} (${mapping.status})`;
                } catch (e) {
                    resultEl.textContent = 'Mapping failed';
                }
            });
        });
    } catch (error) {
        // Here you would call a UI function to show an error message
        console.error("Failed to display search results:", error);
    } finally {
        showLoading(false);
    }
}

// Add the primary event listener
searchButton.addEventListener('click', handleSearch);
searchInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        handleSearch();
    }
});
