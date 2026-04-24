document.querySelectorAll('.alarm-toggle').forEach(button => {
    button.addEventListener('click', async function(e) {
        e.preventDefault();
        const alarmId = this.dataset.alarmId;
        const alarmElement = this.closest('.alarm-item');
        
        try {
            const response = await fetch(`/alarm/toggle/${alarmId}`);
            if (response.ok) {
                alarmElement.classList.toggle('inactive-alarm');
                
                // Optional: Show flash message from response if needed
                const data = await response.json();
                if (data.message) {
                    showFlashMessage(data.message, 'success');
                }
            }
        } catch (error) {
            console.error('Error toggling alarm:', error);
        }
    });
});