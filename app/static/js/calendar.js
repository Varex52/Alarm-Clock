document.addEventListener('DOMContentLoaded', function () {
    const calendarEl = document.getElementById('calendar');
    const eventDetailModal = document.getElementById('event-detail-modal'); // Assume exists
    const addEventModal = document.getElementById('add-event-modal'); // Assume exists
    // Assume modal elements exist: detail-title, detail-start, detail-end, edit-event-btn, delete-event-btn, etc.
    // Assume add/edit form elements exist: event-form, event-title, event-start, event-end, etc.
  
    let currentEditingEvent = null; // To store event being edited
  
    const calendar = new FullCalendar.Calendar(calendarEl, {
        initialView: 'dayGridMonth',
        locale: 'en',
        timeZone: 'local', // Important for date/time interpretation
        headerToolbar: {
            left: 'prev,next today addEventButton', // Add custom button
            center: 'title',
            right: 'dayGridMonth,timeGridWeek,timeGridDay' // Use timeGrid views for time display
        },
        // Define the custom button
        customButtons: {
            addEventButton: {
                text: 'Add Event',
                click: function() {
                    showAddEventModal();
                }
            }
        },
        events: function (info, successCallback, failureCallback) {
            fetch('/api/events') // Fetch events from the new API endpoint
                .then(response => {
                    if (!response.ok) {
                        // Handle authorization errors or other fetch errors
                        if (response.status === 401) {
                            response.json().then(data => {
                                if (data.redirect) {
                                    alert('Authorization needed. Redirecting...');
                                    window.location.href = data.redirect;
                                } else {
                                    alert('Authorization failed.');
                                }
                            });
                        } else {
                             response.json().then(data => alert(`Error fetching events: ${data.error || 'Unknown error'}`));
                        }
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }
                    return response.json();
                })
                .then(events => {
                    // FullCalendar expects ISO8601 date strings
                    successCallback(events);
                })
                .catch(error => {
                    console.error('Error fetching events:', error);
                    failureCallback(error); // Inform FullCalendar about the failure
                    // Optionally display a user-friendly error message on the calendar page
                    // calendarEl.innerHTML = '<p class="text-danger">Could not load calendar events. Please try again later or re-connect your Google Account.</p>';
                });
        },
        eventClick: function (info) {
            // Fetch detailed event info when clicked
            fetchEventDetails(info.event.id);
        },
        // Optional: Allow creating events by clicking on the calendar
        selectable: true,
        select: function(info) {
            // Pre-fill add modal with selected dates/times
             showAddEventModal(info.startStr, info.endStr, info.allDay);
             calendar.unselect(); // Unselect the date range
        },
        // Optional: Allow dragging and resizing events (requires backend update)
        // editable: true,
        // eventDrop: function(info) { handleEventUpdate(info.event); },
        // eventResize: function(info) { handleEventUpdate(info.event); },
        eventTimeFormat: {
            hour: 'numeric',
            meridiem: true
        }
    });
  
    // Render the calendar
    calendar.render();
  
    // --- Modal Handling ---
  
    // Function to close any modal
    function closeModal(modalElement) {
        if (modalElement) {
            modalElement.style.display = 'none';
            // Reset forms within the modal if needed
            const form = modalElement.querySelector('form');
            if (form) form.reset();
            currentEditingEvent = null; // Clear editing state
        }
    }
  
      // Setup close buttons for modals (assuming a common class 'close-modal-btn')
      document.querySelectorAll('.close-modal-btn').forEach(btn => {
          btn.onclick = function() {
              closeModal(btn.closest('.modal')); // Find the parent modal to close
          };
      });
  
    // --- Event Actions ---
  
    function fetchEventDetails(eventId) {
         console.log(`Fetching details for event: ${eventId}`);
         fetch(`/api/event/${eventId}`)
             .then(response => {
                 if (!response.ok) throw new Error(`HTTP error ${response.status}`);
                 return response.json();
             })
             .then(data => {
                 if (data.success) {
                     const event = data.event;
                     console.log('Event details fetched:', event);
                     document.getElementById('detail-title').innerText = event.title;
                     // Format dates for display - adjust formatting as needed
                     const startStr = new Date(event.start).toLocaleString();
                     const endStr = new Date(event.end).toLocaleString();
                     document.getElementById('detail-start').innerText = `Starts: ${startStr}`;
                     document.getElementById('detail-end').innerText = `Ends: ${endStr}`;
                     document.getElementById('detail-description').innerText = `Description: ${event.description || 'None'}`;
                     // Show the detail modal
                     eventDetailModal.style.display = 'block';
  
                     // Set up buttons in the detail modal
                     document.getElementById('delete-event-btn').onclick = function () {
                         if (confirm(`Are you sure you want to delete "${event.title}"?`)) {
                             deleteCalendarEvent(eventId);
                         }
                     };
                      document.getElementById('edit-event-btn').onclick = function () {
                          closeModal(eventDetailModal); // Close detail modal first
                          showEditEventModal(event); // Open edit modal
                      };
  
                 } else {
                     alert(`Error fetching event details: ${data.error}`);
                 }
             })
             .catch(error => {
                  console.error('Error fetching event details:', error);
                  alert('Could not fetch event details. Please try again.');
             });
    }
  
  
    function showAddEventModal(startStr = null, endStr = null, allDay = false) {
        currentEditingEvent = null; // Ensure we are in 'add' mode
        const form = document.getElementById('event-form'); // Assume form ID
        form.reset(); // Clear previous data
  
        // Pre-fill dates if provided by calendar selection
        if (startStr) {
            // Convert FullCalendar's string to the format needed by datetime-local input
            // FullCalendar might give ISO string or other formats depending on allDay
            const startInput = document.getElementById('event-start');
            const endInput = document.getElementById('event-end');
  
            try {
                // Attempt to format for datetime-local (YYYY-MM-DDTHH:mm)
                // This might need adjustment based on exact format of startStr/endStr
                const formatForInput = (dateStr) => {
                    if (!dateStr) return '';
                    const d = new Date(dateStr);
                    // Pad month, day, hour, minute with leading zeros if needed
                     const pad = (num) => num.toString().padStart(2, '0');
                     return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
                };
  
                if (!allDay) {
                    startInput.value = formatForInput(startStr);
                    // Default end time if only start is known (e.g., 1 hour later)
                    endInput.value = endStr ? formatForInput(endStr) : formatForInput(new Date(new Date(startStr).getTime() + 60*60*1000).toISOString());
                } else {
                    // Handle all-day selection if your form supports it differently
                    // Maybe set default times or use separate date inputs
                    startInput.value = formatForInput(startStr + 'T09:00:00'); // Example default time
                    endInput.value = formatForInput(startStr + 'T10:00:00');   // Example default time
                }
            } catch (e) {
                console.error("Error formatting date for input:", e);
                // Fallback or leave empty if formatting fails
                startInput.value = '';
                endInput.value = '';
            }
        }
  
        document.getElementById('event-modal-title').innerText = 'Add New Event'; // Set modal title
        addEventModal.style.display = 'block'; // Show the add/edit modal
  
        // Handle form submission for ADDING
         form.onsubmit = function(e) {
            e.preventDefault();
            submitEventForm(); // Call the combined submit handler
         };
    }
  
     function showEditEventModal(event) {
        currentEditingEvent = event; // Set the event being edited
        const form = document.getElementById('event-form');
        form.reset();
  
        // Pre-fill the form with event data
        document.getElementById('event-title').value = event.title;
         // Format ISO dates for datetime-local input
         const formatForInput = (isoString) => {
             if (!isoString) return '';
             // Assuming ISO string like '2023-10-27T10:00:00Z' or '2023-10-27T10:00:00+01:00'
             // Input requires 'YYYY-MM-DDTHH:mm' in local time
             try {
                 const d = new Date(isoString);
                 const pad = (num) => num.toString().padStart(2, '0');
                 return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
             } catch (e) {
                  console.error("Error formatting date for input:", e);
                  return '';
             }
         };
        document.getElementById('event-start').value = formatForInput(event.start);
        document.getElementById('event-end').value = formatForInput(event.end);
        // Pre-fill other fields like description if your form has them
        // document.getElementById('event-description').value = event.description || '';
  
        document.getElementById('event-modal-title').innerText = 'Edit Event'; // Set modal title
        addEventModal.style.display = 'block'; // Show the same modal
  
         // Handle form submission for EDITING
         form.onsubmit = function(e) {
            e.preventDefault();
            submitEventForm(); // Call the combined submit handler
         };
    }
  
    // Combined function to handle form submission for both Add and Edit
    function submitEventForm() {
        const form = document.getElementById('event-form');
        const title = document.getElementById('event-title').value;
        const startInput = document.getElementById('event-start').value;
        const endInput = document.getElementById('event-end').value;
  
         // --- Date/Time Conversion ---
         let startISO, endISO;
         try {
             // Convert local datetime-local input values to ISO 8601 strings with timezone
             // This assumes the user inputs time in their *local* timezone
             startISO = new Date(startInput).toISOString();
             endISO = new Date(endInput).toISOString();
  
             // Basic validation
              if (!title || !startInput || !endInput) {
                  alert('Please fill in all fields.');
                  return;
              }
              if (new Date(endISO) <= new Date(startISO)) {
                  alert('End time must be after start time.');
                  return;
              }
         } catch (e) {
             alert('Invalid date/time format. Please use YYYY-MM-DDTHH:mm.');
             console.error("Date parsing error:", e);
             return;
         }
         // --- End Date/Time Conversion ---
  
        const eventData = {
            title: title,
            start: startISO, // Send ISO string to backend
            end: endISO,     // Send ISO string to backend
            // Include timeZone if necessary, though ISO string usually sufficient
            // timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone // Send user's local timezone
            // description: document.getElementById('event-description').value // Include if form has it
        };
  
        const isEditing = currentEditingEvent !== null;
        const url = isEditing ? `/api/event/${currentEditingEvent.id}` : '/api/event';
        const method = isEditing ? 'PUT' : 'POST';
  
        fetch(url, {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                // Add CSRF token header if needed
            },
            body: JSON.stringify(eventData)
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Operation successful, update calendar
                const returnedEvent = data.event; // Backend should return the created/updated event
                 if (isEditing) {
                     // Find existing event and update it
                     const existingEvent = calendar.getEventById(currentEditingEvent.id);
                     if (existingEvent) {
                         existingEvent.setProp('title', returnedEvent.title);
                         existingEvent.setStart(returnedEvent.start);
                         existingEvent.setEnd(returnedEvent.end);
                         // Update other props if necessary
                     }
                     alert('Event updated successfully!');
                 } else {
                     // Add new event to calendar
                     calendar.addEvent(returnedEvent);
                     alert('Event added successfully!');
                 }
                closeModal(addEventModal); // Close the form modal
                // calendar.refetchEvents(); // Or refetch all events
            } else {
                // Handle errors reported by the backend
                alert(`Error: ${data.error || 'Could not save event.'}`);
                if (data.redirect) { // Handle potential re-auth needed
                    window.location.href = data.redirect;
                }
            }
        })
        .catch(error => {
            console.error('Error saving event:', error);
            alert('An error occurred while saving the event. Please check the console and try again.');
        });
    }
  
  
    // Function to delete an event
    function deleteCalendarEvent(eventId) {
        fetch(`/api/event/${eventId}`, {
            method: 'DELETE',
             headers: {
                 // Add CSRF token header if needed
             }
        })
        .then(response => {
              // Check if response indicates success even without a JSON body (e.g., 204 No Content)
             if (response.ok) {
                 return response.text().then(text => text ? JSON.parse(text) : { success: true }); // Handle empty response
             } else {
                 // Try to parse error JSON, otherwise use status text
                 return response.json().catch(() => { throw new Error(response.statusText) });
             }
         })
        .then(result => {
            if (result.success) {
                const event = calendar.getEventById(eventId);
                if (event) {
                    event.remove(); // Remove event from calendar view
                }
                alert('Event deleted successfully.');
                closeModal(eventDetailModal); // Close the detail modal
            } else {
                alert(`Error deleting event: ${result.error || 'Unknown error'}`);
                 if (result.redirect) { // Handle potential re-auth needed
                     window.location.href = result.redirect;
                 }
            }
        })
        .catch(error => {
            console.error('Error deleting event:', error);
            alert(`An error occurred while deleting the event: ${error.message}`);
        });
    }
  
    // --- Google Calendar Sync/Connect --- (Keep existing buttons if needed)
    /*
    document.getElementById('add-google-cal').addEventListener('click', function () {
        window.location.href = '/authorize';
    });
    */
  
  });
  
  // Helper function maybe needed outside DOMContentLoaded if modals are complex
  /*
  function closeModalById(modalId) {
      const modal = document.getElementById(modalId);
      if (modal) {
          modal.style.display = 'none';
      }
  }
  */
  