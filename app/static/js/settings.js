document.addEventListener('DOMContentLoaded', function() {
    const currentLocation = location.href;
            
    const navItems = document.querySelectorAll('.setting-item');
            
    navItems.forEach(item => {
        let haha = item.href;
        if (item.href === currentLocation) {
            item.classList.add('active');
        }
    });
});