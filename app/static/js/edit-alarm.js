document.addEventListener("DOMContentLoaded", function () {
    // Elements
    const timeList = document.querySelector(".time-list");
    const minutePrevButton = document.querySelector(".minute-prev");
    const minuteNextButton = document.querySelector(".minute-next");
    const hourPrevButton = document.querySelector(".hour-prev");
    const hourNextButton = document.querySelector(".hour-next");
    const days = document.querySelectorAll(".day");
    const snoozeSwitch = document.querySelector(".switch")
    const snoozeCheckbox = document.getElementById("snooze");
    let timeItems = document.querySelectorAll(".time-item");

    let selectedHour = 15;
    let selectedMinute = 46;
    let selectedDays = [];
    let isSnoozeActive = snoozeCheckbox.checked;
    snoozeSwitch.classList.toggle("active", isSnoozeActive);

    function updateTimeDisplay(hour, minute) {
        const prevTime = `${String(hour).padStart(2, "0")}:${String((minute + 59) % 60).padStart(2, "0")}`;
        const currentTime = `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;
        const nextTime = `${String(hour).padStart(2, "0")}:${String((minute + 1) % 60).padStart(2, "0")}`;

        timeList.innerHTML = `
            <div class="time-item inactive" data-time="${prevTime}">${prevTime}</div>
            <input type="time" class="time-item active" name="time" id="time" value="${currentTime}"></input>
            <div class="time-item inactive" data-time="${nextTime}">${nextTime}</div>
        `;

        timeItems = document.querySelectorAll(".time-item");
        timeItems.forEach(item => {
            item.addEventListener("click", function () {
                document.querySelector(".time-item.active")?.classList.remove("active");
                this.classList.add("active");
                const [hour, minute] = this.getAttribute("data-time").split(":");
                selectedHour = parseInt(hour, 10);
                selectedMinute = parseInt(minute, 10);
                updateTimeDisplay(selectedHour, selectedMinute);
            });
        });
    }

    // Minute controls
    minutePrevButton.addEventListener("click", () => {
        let time = document.getElementById("time").value;
        let hour = Number(time.substring(0,2));
        let minute = Number(time.substring(3, 5));
        minute = (minute + 59) % 60;
        if (minute === 59) {
            hour = (hour + 23) % 24;
        }
        updateTimeDisplay(hour, minute);
    });

    minuteNextButton.addEventListener("click", () => {
        let time = document.getElementById("time").value;
        let hour = Number(time.substring(0,2));
        let minute = Number(time.substring(3, 5));
        minute = (minute + 1) % 60;
        if (minute === 0) {
            hour = (hour + 1) % 24;
        }
        updateTimeDisplay(hour, minute);
    });

    // Hour controls
    hourPrevButton.addEventListener("click", () => {
        let time = document.getElementById("time").value;
        let hour = Number(time.substring(0,2));
        let minute = Number(time.substring(3, 5));
        hour = (hour + 23) % 24;
        updateTimeDisplay(hour, minute);
    });

    hourNextButton.addEventListener("click", () => {
        let time = document.getElementById("time").value;
        let hour = Number(time.substring(0,2));
        let minute = Number(time.substring(3, 5));
        hour = (hour + 1) % 24;
        updateTimeDisplay(hour, minute);
    });

    // Handle day selection
    days.forEach(day => {
        day.addEventListener("click", function () {
            this.classList.toggle("selected");
            const dayValue = this.getAttribute("data-day");
            if (selectedDays.includes(dayValue)) {
                selectedDays = selectedDays.filter(d => d !== dayValue);
            } else {
                selectedDays.push(dayValue);
            }
        });
    });

    // Handle snooze switch
    snoozeSwitch.addEventListener("click", () => {
        isSnoozeActive = !isSnoozeActive;
        snoozeSwitch.classList.toggle("active", isSnoozeActive);
        document.getElementById('snooze').checked = isSnoozeActive;
    });
});