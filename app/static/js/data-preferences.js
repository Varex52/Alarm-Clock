document.addEventListener('DOMContentLoaded', function() {

    const switchInput = document.querySelector('.switch input[type="checkbox"]');

    const loadData = document.getElementById('load-data-button');
    
    const dataDiv = document.querySelector('.data');
    
    switchInput.addEventListener('change', function() {
        if (this.checked) {
            if (dataDiv) dataDiv.style.opacity = '1';
        } else {
            if (dataDiv) dataDiv.style.opacity = '0';
        }
    });
});
