document.addEventListener('DOMContentLoaded', function() {
    console.log("Bluetooth script loaded");

    const scanButton = document.getElementById('scan-button');
    const disconnectButton = document.getElementById('disconnect-button');
    const deviceList = document.getElementById('device-list');
    const statusMessage = document.getElementById('status-message');
    

    if (!scanButton) console.error("Scan button not found");
    if (!statusMessage) console.error("Status message element not found");

    let bluetoothDevice = null;
    let gattServer = null;
    let isConnected = false;

    if (!navigator.bluetooth) {
        console.error("Web Bluetooth API not available");
        statusMessage.textContent = 'Bluetooth API is not available in your browser. Please use Chrome or Edge.';
        scanButton.disabled = true;
        var connectDiv = document.querySelector(".connect");
        if (connectDiv) { 
            connectDiv.style.display = "none";
        }
        return;
    }

    scanButton.addEventListener('click', function() {
        console.log("Scan button clicked");
        statusMessage.textContent = 'Preparing to scan...';
        setTimeout(() => scanForDevices(), 100);
    });

    disconnectButton.addEventListener('click', function() {
        console.log("Disconnect button clicked");
        disconnectDevice();
    });

    const syncButton = document.getElementById('sync-button');
    if (syncButton) {
        syncButton.addEventListener('click', function() {
            console.log("Sync button clicked");
            syncAlarmsToDevice();
        });
    }

    async function scanForDevices() {
        try {
            console.log("Requesting Bluetooth Device...");
            statusMessage.textContent = 'Scanning for devices...';

            bluetoothDevice = await navigator.bluetooth.requestDevice({
                acceptAllDevices: false,
                filters: [{namePrefix: "Clockwise"}]
            });

            console.log("Device selected:", bluetoothDevice);
            statusMessage.textContent = `Found device: ${bluetoothDevice.name || 'Unnamed Device'}`;

            bluetoothDevice.addEventListener('gattserverdisconnected', onDisconnected);
            connect();
        } catch (error) {
            console.error('Bluetooth scan error:', error);
            statusMessage.textContent = `Error scanning: ${error.message || 'Unknown error'}`;
        }
    }

    async function connect() {
        if (!bluetoothDevice) {
            statusMessage.textContent = 'No device selected.';
            return;
        }

        const originalState = {
            statusText: statusMessage.textContent,
            scanButtonText: scanButton.textContent,
            disconnectVisible: disconnectButton.style.display,
            deviceListHTML: deviceList.innerHTML
        };
    

        try {
            statusMessage.textContent = `Connecting to ${bluetoothDevice.name || 'device'}...`;
            console.log("Attempting to connect to GATT server...");

            gattServer = await bluetoothDevice.gatt.connect();
            console.log("Connected to GATT server");

            isConnected = true;
            updateUIForConnectedState();

            statusMessage.textContent = `Connected to ${bluetoothDevice.name || 'device'}.`;

            deviceList.innerHTML = '';
            const listItem = document.createElement('li');
            listItem.classList.add('connected-device');
            listItem.textContent = bluetoothDevice.name || 'Unnamed Device';
            deviceList.appendChild(listItem);

        } catch (error) {
            console.error('Connection error:', error);

            statusMessage.textContent = originalState.statusText;
            scanButton.textContent = originalState.scanButtonText;
            disconnectButton.style.display = originalState.disconnectVisible;
            deviceList.innerHTML = originalState.deviceListHTML;

            statusMessage.textContent = `Error connecting: ${error.message || 'Failed to connect'}`;

            isConnected = false;
            gattServer = null;
            bluetoothDevice = null
        }
    }

    function onDisconnected(event) {
        console.log("Device disconnected event fired");
        isConnected = false;
        gattServer = null;

        updateUIForDisconnectedState();

        statusMessage.textContent = `Device ${bluetoothDevice.name || 'Unknown'} disconnected.`;
    }

    function disconnectDevice() {
        if (bluetoothDevice && isConnected) {
            console.log("Manually disconnecting device");
            if (gattServer && gattServer.connected) {
                gattServer.disconnect();
            } else {
                onDisconnected({ target: bluetoothDevice });
            }
        } else {
            statusMessage.textContent = 'Status: Not connected.';
        }
    }

    async function syncAlarmsToDevice() {
        if (!isConnected) {
            statusMessage.textContent = 'Please connect to a device first.';
            return;
        }

        statusMessage.textContent = 'Syncing alarms to device...';
        console.log("Starting alarm sync process");

        try {
            const response = await fetch('/api/alarms');
            const data = await response.json();

            console.log("Fetched alarms:", data);

            if (data.success) {
                await new Promise(resolve => setTimeout(resolve, 1500));

                await fetch('/api/sync', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({ success: true })
                });

                statusMessage.textContent = 'Alarms synced successfully!';

                const tempStatus = document.createElement('div');
                tempStatus.classList.add('flash-message', 'success');
                tempStatus.textContent = 'Alarms synchronized to device';
                document.querySelector('main').prepend(tempStatus);

                setTimeout(() => {
                    tempStatus.remove();
                }, 5000);
            } else {
                throw new Error('Failed to fetch alarms');
            }
        } catch (error) {
            console.error('Sync error:', error);
            statusMessage.textContent = `Error syncing: ${error.message || 'Failed to sync'}`;
        }
    }

    function updateUIForConnectedState() {
        console.log("Updating UI for connected state");
        disconnectButton.style.display = 'block';
        disconnectButton.disabled = false;
        scanButton.textContent = 'Rescan';
        statusMessage.textContent = 'Status: Connected'

        const noDevicesMessage = deviceList.querySelector('.no-devices');
        if (noDevicesMessage) {
            noDevicesMessage.remove();
        }
    }

    function updateUIForDisconnectedState() {
        console.log("Updating UI for disconnected state");
        scanButton.textContent = 'Scan for Devices';
        disconnectButton.disabled = true;
        disconnectButton.style.display = 'none';
        statusMessage.textConect = 'Status: Not Connected'

        deviceList.innerHTML = '<li class="no-devices normal-text">No devices found. Click "Scan for Devices" to search.</li>';
    }
});