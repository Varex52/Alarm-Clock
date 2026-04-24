document.addEventListener('DOMContentLoaded', function() {
    const autoAlarmToggle = document.querySelector('.auto-status-select .switch input');
    const setupDiv = document.querySelector('.setup');
    const days = document.querySelectorAll('.day');
    const userInputs = document.querySelectorAll('.user-input');

    // Auto-alarm toggle functionality
    if (autoAlarmToggle) {
        autoAlarmToggle.addEventListener('change', function() {
            // Update UI
            const statusText = document.querySelector('.auto-status');
            if (this.checked) {
                statusText.textContent = 'Automatic alarms on';
                if (setupDiv) setupDiv.style.opacity = '1';
            } else {
                statusText.textContent = 'Turn on automatic alarms';
                if (setupDiv) setupDiv.style.opacity = '0.5';
            }

            // Send toggle status to backend
            fetch('/settings/auto-alarm/toggle', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            })
            .then(response => response.json())
            .then(data => {
                console.log('Auto-alarm toggle updated:', data);
                // Sync with ThingsBoard
                syncAutoAlarmData();
            })
            .catch(error => {
                console.error('Error updating auto-alarm status:', error);
            });
        });
    }

    // Save auto-alarm settings when inputs change
    userInputs.forEach(input => {
        input.addEventListener('change', function() {
            saveAutoAlarmSettings();
        });
    });

    // Day selection functionality
    days.forEach(day => {
        day.addEventListener("click", function () {
            this.classList.toggle("selected");
            saveAutoAlarmSettings();
        });
    });

    // Function to save auto-alarm settings
    function saveAutoAlarmSettings() {
        const alertBeforeEvent = document.querySelector('input[name="alert_before_event"]').value;
        const snoozeLength = document.querySelector('input[name="snooze_length"]').value;
        const buzzerFrequency = document.querySelector('input[name="buzzer_frequency"]').value;

        // Get selected days
        const selectedDays = [];
        document.querySelectorAll('.day.selected').forEach(day => {
            selectedDays.push(day.getAttribute('data-day'));
        });

        // Send data to backend
        fetch('/settings/auto-alarm/update', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                alert_before_event: alertBeforeEvent,
                snooze_length: snoozeLength,
                buzzer_frequency: buzzerFrequency,
                days: selectedDays
            })
        })
        .then(response => response.json())
        .then(data => {
            console.log('Auto-alarm settings updated:', data);

            // Sync with ThingsBoard
            syncAutoAlarmData();
        })
        .catch(error => {
            console.error('Error updating auto-alarm settings:', error);
        });
    }

    // Function to sync auto-alarm data with ThingsBoard
    function syncAutoAlarmData() {
        fetch('/sync')
            .then(response => response.json())
            .then(data => {
                console.log('Auto-alarm data synced:', data);
            })
            .catch(error => {
                console.error('Error syncing auto-alarm data:', error);
            });
    }

    // Add date range form handling
    const addDateRangeForm = document.querySelector('.add-date-range-form');
    if (addDateRangeForm) {
        addDateRangeForm.addEventListener('submit', function(e) {
            e.preventDefault();

            const formData = new FormData(this);

            // Send to backend
            fetch('/settings/date-range/add', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    // Add the new date range to the UI
                    const dateRangesContainer = document.querySelector('.date-ranges');

                    // Remove any sample date ranges
                    document.querySelectorAll('.sample-date').forEach(el => {
                        el.remove();
                    });

                    const newDateRange = document.createElement('div');
                    newDateRange.className = 'date-range-item';
                    newDateRange.innerHTML = `
                        <p class="preferences-text">${data.start_date} - ${data.end_date}</p>
                        <div class="range-buttons">
                            <button class="range-btn" data-id="${data.id}" data-action="delete" onclick="deleteDateRange(${data.id})">
                                <img src="/static/img/delete.png" alt="Delete icon">
                            </button>
                        </div>
                    `;

                    dateRangesContainer.appendChild(newDateRange);

                    // Reset form and hide it
                    this.reset();
                    this.style.display = 'none';
                    document.getElementById('show-date-form-btn').style.display = 'block';

                    // Sync with ThingsBoard
                    syncAutoAlarmData();
                } else {
                    alert('Error adding date range: ' + data.message);
                }
            })
            .catch(error => {
                console.error('Error adding date range:', error);
                alert('Error adding date range. Please try again.');
            });
        });
    }

    // Make deleteDateRange available globally
    window.deleteDateRange = function(rangeId) {
        if (!confirm('Are you sure you want to delete this date range?')) {
            return;
        }

        fetch(`/settings/date-range/delete/${rangeId}`, {
            method: 'POST'
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                // Remove the date range from the UI
                const dateRangeElement = document.querySelector(`.range-btn[data-id="${rangeId}"]`).closest('.date-range-item');
                if (dateRangeElement) {
                    dateRangeElement.remove();
                }

                // Sync with ThingsBoard
                syncAutoAlarmData();
            } else {
                alert('Error deleting date range: ' + data.message);
            }
        })
        .catch(error => {
            console.error('Error deleting date range:', error);
            alert('Error deleting date range. Please try again.');
        });
    };
});