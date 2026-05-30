/**
 * AWS Cost Optimizer Dashboard Controller
 */

// Application State
let state = {
  recommendations: [],
  filteredRecommendations: [],
  optimizedCount: 0,
  savingsRealized: 0,
  activeFilter: 'ALL',
  searchQuery: '',
  settings: {
    mockMode: true,
    apiUrl: 'http://localhost:8000/api',
    dryRun: true
  },
  logs: []
};

// Initializer
document.addEventListener('DOMContentLoaded', () => {
  loadSettings();
  setupEventListeners();
  fetchRecommendations();
});

// Load Config from LocalStorage
function loadSettings() {
  const savedSettings = localStorage.getItem('aws_cost_optimizer_settings');
  if (savedSettings) {
    try {
      state.settings = { ...state.settings, ...JSON.parse(savedSettings) };
    } catch (e) {
      console.error("Could not parse saved configurations, using defaults.");
    }
  }
  
  // Sync values to UI inputs
  document.getElementById('settings-mock-mode').checked = state.settings.mockMode;
  document.getElementById('settings-api-url').value = state.settings.apiUrl;
  document.getElementById('settings-dry-run').checked = state.settings.dryRun;
  
  // Update UI status badges
  updateConnectionStatus();
}

// Save Settings to LocalStorage
function saveSettings() {
  state.settings.mockMode = document.getElementById('settings-mock-mode').checked;
  state.settings.apiUrl = document.getElementById('settings-api-url').value.trim();
  state.settings.dryRun = document.getElementById('settings-dry-run').checked;
  
  localStorage.setItem('aws_cost_optimizer_settings', JSON.stringify(state.settings));
  toggleModal('settings-modal', false);
  
  addTerminalLine("SYSTEM", `Configuration changes saved. Mock Mode: ${state.settings.mockMode}, Dry Run: ${state.settings.dryRun}`);
  updateConnectionStatus();
  
  // Reload recommendations with new backend API/Mock configuration
  fetchRecommendations();
}

// Update connection status label in sidebar
function updateConnectionStatus() {
  const dot = document.getElementById('conn-status-dot');
  const text = document.getElementById('conn-status-text');
  
  if (state.settings.mockMode) {
    dot.className = 'status-dot warning';
    text.innerText = 'Mock Mode Active';
  } else {
    dot.className = 'status-dot';
    text.innerText = 'Connected to API';
  }
}

// Hook up UI Interactions
function setupEventListeners() {
  // Service filter click handlers
  const filterButtons = document.querySelectorAll('.filter-btn');
  filterButtons.forEach(btn => {
    btn.addEventListener('click', (e) => {
      filterButtons.forEach(b => b.classList.remove('active'));
      e.target.classList.add('active');
      state.activeFilter = e.target.getAttribute('data-service');
      applyFilters();
    });
  });

  // Search input handler
  const searchInput = document.getElementById('search-input');
  searchInput.addEventListener('input', (e) => {
    state.searchQuery = e.target.value.toLowerCase();
    applyFilters();
  });

  // Settings triggers
  document.getElementById('btn-settings').addEventListener('click', () => toggleModal('settings-modal', true));
  document.getElementById('modal-close-btn').addEventListener('click', () => toggleModal('settings-modal', false));
  document.getElementById('btn-cancel-settings').addEventListener('click', () => toggleModal('settings-modal', false));
  document.getElementById('btn-save-settings').addEventListener('click', saveSettings);
  
  // Manual scan trigger
  document.getElementById('btn-refresh').addEventListener('click', fetchRecommendations);

  // Close log drawer trigger
  document.getElementById('log-drawer-close-btn').addEventListener('click', () => {
    document.getElementById('log-drawer').classList.remove('open');
  });
}

// Modal open/close helper
function toggleModal(modalId, open) {
  const modal = document.getElementById(modalId);
  if (open) {
    modal.classList.add('open');
  } else {
    modal.classList.remove('open');
  }
}

// Retrieve recommendations (Local Mock or API)
async function fetchRecommendations() {
  const loader = document.getElementById('table-loader');
  const emptyState = document.getElementById('table-empty-state');
  const tableBody = document.getElementById('recommendations-table-body');
  
  tableBody.innerHTML = '';
  loader.style.display = 'table-row-group';
  emptyState.style.display = 'none';

  addTerminalLine("SYSTEM", "Starting infrastructure analysis scan...");

  // Reset metrics if loading fresh
  state.recommendations = [];

  setTimeout(async () => {
    if (state.settings.mockMode) {
      // Pull data from local mock-data file
      state.recommendations = JSON.parse(JSON.stringify(window.MOCK_RECOMMENDATIONS || []));
      addTerminalLine("SUCCESS", `Infrastructure scan completed. Located ${state.recommendations.length} optimization opportunities in database (MOCK).`);
      processLoadedData();
    } else {
      // Call actual API Gateway endpoint
      const endpoint = `${state.settings.apiUrl}/recommendations`;
      addTerminalLine("SYSTEM", `Initiating HTTP GET query to backend server: ${endpoint}`);
      try {
        const response = await fetch(endpoint, {
          method: 'GET',
          headers: { 'Accept': 'application/json' }
        });
        
        if (!response.ok) {
          throw new Error(`HTTP network error: status ${response.status}`);
        }
        
        const data = await response.json();
        state.recommendations = data;
        addTerminalLine("SUCCESS", `Infrastructure scan completed. Successfully pulled ${state.recommendations.length} real-time active recommendations from AWS.`);
        processLoadedData();
      } catch (err) {
        addTerminalLine("DANGER", `AWS API scan execution failed: ${err.message}. Reverting to local simulation fallback.`);
        console.error(err);
        
        // Graceful fallback to mock data so dashboard doesn't crash
        state.recommendations = JSON.parse(JSON.stringify(window.MOCK_RECOMMENDATIONS || []));
        state.settings.mockMode = true;
        document.getElementById('settings-mock-mode').checked = true;
        localStorage.setItem('aws_cost_optimizer_settings', JSON.stringify(state.settings));
        updateConnectionStatus();
        processLoadedData();
      }
    }
  }, 600); // Visual latency buffer to showcase transitions
}

// Metrics and charts recalculation after retrieval
function processLoadedData() {
  document.getElementById('table-loader').style.display = 'none';
  
  // Filter out any optimized items from calculations
  state.filteredRecommendations = [...state.recommendations];
  
  calculateMetrics();
  applyFilters();
  renderCharts();
}

// Calculate top KPIs and gauge values
function calculateMetrics() {
  // Sum up savings of items with status 'active'
  const activeItems = state.recommendations.filter(item => item.status === 'active');
  const potentialSavings = activeItems.reduce((acc, cur) => acc + cur.savings, 0);
  
  // Update Visual cards
  document.getElementById('stat-savings').innerText = `$${potentialSavings.toFixed(2)}`;
  document.getElementById('stat-active-recommendations').innerText = activeItems.length;
  document.getElementById('stat-optimized-count').innerText = state.optimizedCount;
  document.getElementById('stat-savings-realized').innerText = `$${state.savingsRealized.toFixed(2)}`;
  
  // Dynamic calculation of efficiency score
  // Starting point of 68%. Increases proportionally as resources are optimized.
  const startingScore = 68;
  const maxScoreIncrease = 32;
  const totalOriginalCount = state.recommendations.length || 1;
  const progressRatio = state.optimizedCount / totalOriginalCount;
  const currentScore = Math.min(100, Math.round(startingScore + (progressRatio * maxScoreIncrease)));
  
  document.getElementById('efficiency-score-value').innerText = `${currentScore}%`;
  
  // Render Circular Gauge stroke progress
  const fillCircle = document.getElementById('efficiency-circle');
  if (fillCircle) {
    const radius = 28;
    const circumference = 2 * Math.PI * radius; // ~175.92
    const offset = circumference - (currentScore / 100) * circumference;
    fillCircle.style.strokeDashoffset = offset;
  }
}

// Category and Search Filtering
function applyFilters() {
  state.filteredRecommendations = state.recommendations.filter(item => {
    // 1. Filter out already optimized items (they are hidden from the pending action list)
    if (item.status !== 'active') return false;
    
    // 2. Filter by service tag
    const matchesService = (state.activeFilter === 'ALL' || item.service === state.activeFilter);
    
    // 3. Search query fuzzy match
    const matchesSearch = (
      item.name.toLowerCase().includes(state.searchQuery) ||
      item.id.toLowerCase().includes(state.searchQuery) ||
      item.reason.toLowerCase().includes(state.searchQuery) ||
      item.category.toLowerCase().includes(state.searchQuery)
    );
    
    return matchesService && matchesSearch;
  });

  renderTable();
}

// Populate the main resource recommendation list
function renderTable() {
  const tableBody = document.getElementById('recommendations-table-body');
  const emptyState = document.getElementById('table-empty-state');
  
  tableBody.innerHTML = '';
  
  if (state.filteredRecommendations.length === 0) {
    emptyState.style.display = 'block';
    return;
  }
  
  emptyState.style.display = 'none';
  
  state.filteredRecommendations.forEach(item => {
    const tr = document.createElement('tr');
    tr.id = `row-${item.id}`;
    
    // Service SVG lookup helper
    const serviceSvg = getServiceIconSvg(item.service);
    
    // Format Tags
    let tagHtml = '';
    if (item.metadata && item.metadata.tags) {
      tagHtml = `<div class="tag-container">`;
      Object.entries(item.metadata.tags).slice(0, 2).forEach(([key, val]) => {
        tagHtml += `<span class="tag-badge" title="${key}: ${val}">${key}:${val}</span>`;
      });
      tagHtml += `</div>`;
    }
    
    tr.innerHTML = `
      <td>
        <span class="service-badge ${item.service.toLowerCase()}">
          ${serviceSvg}
          ${item.service}
        </span>
      </td>
      <td>
        <div class="resource-info">
          <span class="resource-name" title="${item.name}">${item.name}</span>
          <span class="resource-id-str">${item.id}</span>
        </div>
      </td>
      <td>
        <div class="resource-info">
          <span style="font-weight: 500;">${item.category}</span>
          <span style="font-size: 11px; color: var(--text-muted);">${item.resource_type}</span>
        </div>
      </td>
      <td>
        <span style="font-size: 12px; font-weight: 500; color: var(--text-secondary);">${item.region}</span>
      </td>
      <td>
        <span class="cost-display">$${item.cost.toFixed(2)}</span>
      </td>
      <td>
        <span class="savings-display">$${item.savings.toFixed(2)}</span>
      </td>
      <td class="reason-col">
        ${item.reason}
        ${tagHtml}
      </td>
      <td>
        <div class="action-btn-wrapper">
          <button class="btn-optimize" onclick="triggerOptimization('${item.id}')">
            Optimize
          </button>
        </div>
      </td>
    `;
    
    tableBody.appendChild(tr);
  });
}

// Get raw SVG string for badges
function getServiceIconSvg(service) {
  switch (service) {
    case 'EC2':
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="20" rx="4"/><path d="M6 12h12M12 6v12"/></svg>`;
    case 'EBS':
    case 'Snapshots':
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>`;
    case 'RDS':
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22c5.523 0 10-4.477 10-10S17.523 2 12 2 2 6.477 2 12s4.477 10 10 10z"/><path d="M12 6v12M6 12h12"/></svg>`;
    case 'EIP':
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="m16 12-4-4-4 4M12 8v8"/></svg>`;
    case 'ELB':
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h16M12 4v16"/></svg>`;
    default:
      return `<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/></svg>`;
  }
}

// Chart.js rendering helper
function renderCharts() {
  // 1. Calculate savings share by Service category
  const serviceSummary = {};
  state.recommendations.forEach(item => {
    if (item.status === 'active') {
      serviceSummary[item.service] = (serviceSummary[item.service] || 0) + item.savings;
    }
  });

  // If no recommendations are active, keep the keys for chart labels to prevent crashes
  if (Object.keys(serviceSummary).length === 0) {
    serviceSummary['Finished!'] = 0.01;
  }
  
  // Render Doughnut chart
  window.updateServiceChart('service-savings-chart', serviceSummary);

  // 2. Sum up total savings rate for line trend calculations
  const activeItems = state.recommendations.filter(item => item.status === 'active');
  const totalMonthlySavings = activeItems.reduce((acc, cur) => acc + cur.savings, 0);

  // Render Line chart
  window.updateTrendChart('savings-trend-chart', totalMonthlySavings);
}

// Fire POST /optimize action pipeline
async function triggerOptimization(resourceId) {
  // Find resource profile
  const target = state.recommendations.find(item => item.id === resourceId);
  if (!target) return;

  // Slide open the terminal log drawer
  const logDrawer = document.getElementById('log-drawer');
  logDrawer.classList.add('open');
  
  const terminal = document.getElementById('terminal-content');
  terminal.innerHTML = ''; // Clear past logs

  addTerminalLine("SYSTEM", `Remediation execution pipeline engaged for resource: ${resourceId}`);
  addTerminalLine("SYSTEM", `Target details: Service: ${target.service}, Action: ${target.action}, Estimated Monthly Waste: $${target.cost.toFixed(2)}`);
  
  const dryRunMode = state.settings.dryRun;
  
  if (state.settings.mockMode) {
    // Local execution simulator
    addTerminalLine("SYSTEM", "Local simulation active. Running API Gateway mock response...");
    
    setTimeout(() => {
      // Construct realistic output logs
      addTerminalLine("SYSTEM", `Connecting to IAM remediation executor policy... OK`);
      addTerminalLine("SYSTEM", `Validating resource credentials for ID ${resourceId}... OK`);
      
      if (dryRunMode) {
        addTerminalLine("WARNING", `[DRY-RUN] Command syntax: aws ec2 ${target.action === 'stop_instance' ? 'stop-instances' : 'delete'} --resource ${resourceId} --dry-run`);
        addTerminalLine("SUCCESS", `[DRY-RUN] Dry run verification passed successfully. Permissions checked. No active charges altered.`);
        addTerminalLine("SYSTEM", "Pipeline closed. Visual states remain active (change settings to disable Dry Run to see state updates).");
      } else {
        addTerminalLine("SYSTEM", `Executing boto3 client command parameter execution...`);
        
        // Action specific text log outputs
        setTimeout(() => {
          if (target.action === 'stop_instance') {
            addTerminalLine("SUCCESS", `AWS API Response: Instance ${resourceId} successfully stopped.`);
            addTerminalLine("SUCCESS", `Realized compute savings: $${target.savings.toFixed(2)}/month.`);
          } else if (target.action === 'delete_volume') {
            addTerminalLine("SUCCESS", `AWS API Response: Volume ${resourceId} successfully deleted.`);
            addTerminalLine("SUCCESS", `Reclaimed storage savings: $${target.savings.toFixed(2)}/month.`);
          } else if (target.action === 'upgrade_volume') {
            addTerminalLine("SUCCESS", `AWS API Response: Volume ${resourceId} modified type to gp3.`);
            addTerminalLine("SUCCESS", `Realized lifecycle upgrade savings: $${target.savings.toFixed(2)}/month.`);
          } else if (target.action === 'release_address') {
            addTerminalLine("SUCCESS", `AWS API Response: Elastic IP address ${resourceId} successfully released.`);
            addTerminalLine("SUCCESS", `Reclaimed allocation savings: $${target.savings.toFixed(2)}/month.`);
          } else if (target.action === 'stop_rds') {
            addTerminalLine("SUCCESS", `AWS API Response: RDS database replica stopping cleanly.`);
            addTerminalLine("SUCCESS", `Realized compute savings: $${target.savings.toFixed(2)}/month.`);
          } else if (target.action === 'delete_snapshot') {
            addTerminalLine("SUCCESS", `AWS API Response: Backup snapshot deleted.`);
            addTerminalLine("SUCCESS", `Reclaimed snapshot savings: $${target.savings.toFixed(2)}/month.`);
          } else {
            addTerminalLine("SUCCESS", `AWS API Response: Resource deleted successfully.`);
            addTerminalLine("SUCCESS", `Reclaimed savings: $${target.savings.toFixed(2)}/month.`);
          }

          // Mark item as optimized in application memory state
          target.status = 'optimized';
          state.optimizedCount++;
          state.savingsRealized += target.savings;
          
          addTerminalLine("SYSTEM", "Remediation transaction closed. Updating metrics charts...");
          
          // Re-render UI components smoothly
          calculateMetrics();
          applyFilters();
          renderCharts();
        }, 800);
      }
    }, 500);
    
  } else {
    // Send network call to real backend API Gateway!
    const endpoint = `${state.settings.apiUrl}/optimize`;
    addTerminalLine("SYSTEM", `POST Call => ${endpoint}`);
    
    try {
      const payload = {
        resource_id: resourceId,
        action: target.action,
        dry_run: dryRunMode
      };
      
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      if (!response.ok) {
        throw new Error(`Server returned error status code: ${response.status}`);
      }
      
      const result = await response.json();
      
      // Stream server-side logs to drawer terminal
      if (result.log && Array.isArray(result.log)) {
        result.log.forEach(line => {
          if (line.includes("FAILED") || line.includes("error")) {
            addTerminalLine("DANGER", line);
          } else if (line.includes("WARNING") || line.includes("DRY RUN")) {
            addTerminalLine("WARNING", line);
          } else if (line.includes("successfully") || line.includes("reclaimed") || line.includes("invoked")) {
            addTerminalLine("SUCCESS", line);
          } else {
            addTerminalLine("SYSTEM", line);
          }
        });
      }
      
      if (result.success) {
        if (!dryRunMode) {
          target.status = 'optimized';
          state.optimizedCount++;
          state.savingsRealized += target.savings;
          
          addTerminalLine("SYSTEM", "Local database sync: Resource flagged as optimized.");
          calculateMetrics();
          applyFilters();
          renderCharts();
        } else {
          addTerminalLine("WARNING", "Dry-run verification completed. No resources were modified in AWS.");
        }
      } else {
        addTerminalLine("DANGER", `Server remediation command failed: ${result.message}`);
      }
      
    } catch (err) {
      addTerminalLine("DANGER", `Network transmission failure to optimization executor: ${err.message}`);
      console.error(err);
    }
  }
}

// Append line to the sliding Drawer Terminal
function addTerminalLine(type, text) {
  const terminal = document.getElementById('terminal-content');
  if (!terminal) return;

  const timestamp = new Date().toLocaleTimeString();
  const div = document.createElement('div');
  
  let className = 'terminal-line';
  let prefix = `[${timestamp}] [INFO]`;
  
  if (type === 'SUCCESS') {
    className = 'terminal-line success';
    prefix = `[${timestamp}] [OK]`;
  } else if (type === 'WARNING') {
    className = 'terminal-line warning';
    prefix = `[${timestamp}] [WARN]`;
  } else if (type === 'DANGER') {
    className = 'terminal-line danger';
    prefix = `[${timestamp}] [ERROR]`;
  } else if (type === 'SYSTEM') {
    className = 'terminal-line system';
    prefix = `[${timestamp}] [SYS]`;
  }
  
  div.className = className;
  div.innerText = `${prefix} ${text}`;
  terminal.appendChild(div);
  
  // Auto Scroll to bottom
  terminal.scrollTop = terminal.scrollHeight;
}

// Make triggers globally accessible for onclick elements
window.triggerOptimization = triggerOptimization;
window.fetchRecommendations = fetchRecommendations;
