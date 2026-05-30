/**
 * ChartJS Configuration for AWS Cost Optimizer Dashboard
 */

let serviceChartInstance = null;
let trendChartInstance = null;

// Color Theme definitions (Neon theme)
const CHART_THEME = {
  EC2: {
    color: '#a855f7', // Purple
    border: '#c084fc',
    gradientStart: 'rgba(168, 85, 247, 0.4)',
    gradientEnd: 'rgba(168, 85, 247, 0.0)'
  },
  EBS: {
    color: '#06b6d4', // Cyan
    border: '#22d3ee',
    gradientStart: 'rgba(6, 182, 212, 0.4)',
    gradientEnd: 'rgba(6, 182, 212, 0.0)'
  },
  RDS: {
    color: '#10b981', // Emerald
    border: '#34d399',
    gradientStart: 'rgba(16, 185, 129, 0.4)',
    gradientEnd: 'rgba(16, 185, 129, 0.0)'
  },
  EIP: {
    color: '#f59e0b', // Amber
    border: '#fbbf24',
    gradientStart: 'rgba(245, 158, 11, 0.4)',
    gradientEnd: 'rgba(245, 158, 11, 0.0)'
  },
  Snapshots: {
    color: '#3b82f6', // Indigo/Blue
    border: '#60a5fa',
    gradientStart: 'rgba(59, 130, 246, 0.4)',
    gradientEnd: 'rgba(59, 130, 246, 0.0)'
  },
  ELB: {
    color: '#ec4899', // Pink
    border: '#f472b6',
    gradientStart: 'rgba(236, 72, 153, 0.4)',
    gradientEnd: 'rgba(236, 72, 153, 0.0)'
  }
};

/**
 * Renders or updates the Doughnut chart for Savings by Service Category
 */
function updateServiceChart(canvasId, dataSummary) {
  const ctx = document.getElementById(canvasId).getContext('2d');
  
  const labels = Object.keys(dataSummary);
  const dataValues = Object.values(dataSummary);
  
  const backgroundColors = labels.map(label => CHART_THEME[label]?.color || '#94a3b8');
  const borderColors = labels.map(label => CHART_THEME[label]?.border || '#cbd5e1');

  if (serviceChartInstance) {
    serviceChartInstance.data.labels = labels;
    serviceChartInstance.data.datasets[0].data = dataValues;
    serviceChartInstance.data.datasets[0].backgroundColor = backgroundColors;
    serviceChartInstance.data.datasets[0].borderColor = borderColors;
    serviceChartInstance.update();
    return;
  }

  serviceChartInstance = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: labels,
      datasets: [{
        data: dataValues,
        backgroundColor: backgroundColors,
        borderColor: borderColors,
        borderWidth: 2,
        hoverOffset: 12
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: 'right',
          labels: {
            color: '#e2e8f0',
            font: {
              family: "'Outfit', 'Inter', sans-serif",
              size: 12,
              weight: '500'
            },
            padding: 15,
            usePointStyle: true,
            pointStyle: 'circle'
          }
        },
        tooltip: {
          backgroundColor: 'rgba(15, 23, 42, 0.95)',
          titleColor: '#f8fafc',
          bodyColor: '#e2e8f0',
          borderColor: 'rgba(255, 255, 255, 0.1)',
          borderWidth: 1,
          padding: 12,
          callbacks: {
            label: function(context) {
              let label = context.label || '';
              if (label) {
                label += ': ';
              }
              if (context.parsed !== null) {
                label += new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(context.parsed);
              }
              return label;
            }
          }
        }
      },
      cutout: '72%',
      animation: {
        animateScale: true,
        animateRotate: true
      }
    }
  });
}

/**
 * Renders or updates the line chart showing projected savings trends
 */
function updateTrendChart(canvasId, monthlySavings) {
  const ctx = document.getElementById(canvasId).getContext('2d');
  
  // Create gorgeous blue-indigo gradient for background fill
  const gradient = ctx.createLinearGradient(0, 0, 0, 300);
  gradient.addColorStop(0, 'rgba(99, 102, 241, 0.35)'); // Glowing Indigo
  gradient.addColorStop(0.5, 'rgba(99, 102, 241, 0.1)');
  gradient.addColorStop(1, 'rgba(99, 102, 241, 0.0)');

  // Generate 6 months of labels
  const months = [];
  const currentDate = new Date();
  for (let i = 0; i < 6; i++) {
    const d = new Date(currentDate.getFullYear(), currentDate.getMonth() + i, 1);
    months.push(d.toLocaleString('default', { month: 'short' }));
  }

  // Calculate cumulative savings projection over 6 months
  const cumulativeData = [];
  let tempSum = 0;
  for (let i = 0; i < 6; i++) {
    tempSum += monthlySavings;
    cumulativeData.push(tempSum);
  }

  if (trendChartInstance) {
    trendChartInstance.data.datasets[0].data = cumulativeData;
    trendChartInstance.update();
    return;
  }

  trendChartInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels: months,
      datasets: [{
        label: 'Cumulative Savings Projection',
        data: cumulativeData,
        backgroundColor: gradient,
        borderColor: '#6366f1',
        borderWidth: 3,
        pointBackgroundColor: '#818cf8',
        pointBorderColor: '#0f172a',
        pointBorderWidth: 2,
        pointRadius: 6,
        pointHoverRadius: 8,
        tension: 0.4,
        fill: true
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: false
        },
        tooltip: {
          backgroundColor: 'rgba(15, 23, 42, 0.95)',
          titleColor: '#f8fafc',
          bodyColor: '#e2e8f0',
          borderColor: 'rgba(255, 255, 255, 0.1)',
          borderWidth: 1,
          padding: 12,
          callbacks: {
            label: function(context) {
              return `Projection: ${new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(context.parsed.y)}`;
            }
          }
        }
      },
      scales: {
        x: {
          grid: {
            color: 'rgba(255, 255, 255, 0.05)',
            borderDash: [5, 5]
          },
          ticks: {
            color: '#94a3b8',
            font: {
              family: "'Outfit', 'Inter', sans-serif"
            }
          }
        },
        y: {
          grid: {
            color: 'rgba(255, 255, 255, 0.05)',
            borderDash: [5, 5]
          },
          ticks: {
            color: '#94a3b8',
            font: {
              family: "'Outfit', 'Inter', sans-serif"
            },
            callback: function(value) {
              return '$' + value;
            }
          }
        }
      }
    }
  });
}

// Bind to window for global access
if (typeof window !== 'undefined') {
  window.updateServiceChart = updateServiceChart;
  window.updateTrendChart = updateTrendChart;
}
