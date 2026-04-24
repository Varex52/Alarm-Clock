function openNav(){
    document.getElementById('navbar').style.marginRight = 0;
}

function closeNav(){
    document.getElementById('navbar').style.marginRight = '-20vw';
}

function syncAlarms() {
    fetch("/sync")
        .then(response =>{
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.json();
    })
    .then(data => {
        if (data.status === "failed") {
            console.error("Sync failed:", data.error);
            } else {
                console.log("Synced successfully:", data);
            }
        })

        .catch(error => {
            console.error("Sync error:", error);
        });
}

// Call frequently
const SYNC_INTERVAL = 3000;
let syncInterval = setInterval(syncAlarms, SYNC_INTERVAL);

// Call once immediately
syncAlarms();