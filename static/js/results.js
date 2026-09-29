/* results.js — Public live results page */

document.addEventListener('DOMContentLoaded', () => {

  async function loadResults() {
    const now  = new Date().toLocaleTimeString();
    const data = await API.get('/api/public/results');

    if (data.output) {
      writeTerm('term-results', data.output, true);
    }

    if (data.ok) {
      renderResultsChart(data.results, 'results-chart', 'total-votes', 'leader-banner');
      const upd = document.getElementById('last-updated');
      if (upd) upd.textContent = `Last updated: ${now}`;
    } else {
      document.getElementById('results-chart').innerHTML =
        '<p class="text-muted text-sm">Could not load results. Make sure Admin is running and voting is configured.</p>';
    }
  }

  document.getElementById('btn-refresh').addEventListener('click', loadResults);

  // Initial load
  loadResults();

  // Auto-refresh every 30s
  setInterval(loadResults, 30000);
});
