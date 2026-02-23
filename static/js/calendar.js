// calendar.js
// Calendar initialization and utilities
document.addEventListener('DOMContentLoaded', function() {
    initializeCalendar();
    setupEventHandlers();
});

function initializeCalendar() {
    const calendarEl = document.getElementById('calendar');
    if (!calendarEl) return;
    
    const calendar = new FullCalendar.Calendar(calendarEl, {
        initialView: 'dayGridMonth',
        headerToolbar: {
            left: 'prev,next today',
            center: 'title',
            right: 'dayGridMonth,timeGridWeek,timeGridDay'
        },
        events: '/api/rides',
        eventClick: function(info) {
            window.location.href = info.event.url;
        },
        eventDidMount: function(info) {
            // Add tooltip
            const available = info.event.extendedProps.available;
            const total = info.event.extendedProps.max_participants;
            info.el.setAttribute('title', 
                `${info.event.title}\nAvailable: ${available}/${total} spots`
            );
            
            // Add availability badge
            const badge = document.createElement('span');
            badge.className = 'event-availability-badge';
            badge.textContent = `${available}/${total}`;
            info.el.querySelector('.fc-event-title').appendChild(badge);
        },
        dateClick: function(info) {
            // Handle date click - maybe show rides for that day
            console.log('Date clicked:', info.dateStr);
        },
        loading: function(isLoading) {
            // Show/hide loading spinner
            const spinner = document.getElementById('calendar-spinner');
            if (spinner) {
                spinner.style.display = isLoading ? 'block' : 'none';
            }
        },
        // Localization
        locale: 'en',
        firstDay: 0, // Sunday
        buttonText: {
            today: 'Today',
            month: 'Month',
            week: 'Week',
            day: 'Day'
        }
    });
    
    calendar.render();
}

function setupEventHandlers() {
    // Add rider button in booking form
    const addRiderBtn = document.getElementById('addRider');
    if (addRiderBtn) {
        addRiderBtn.addEventListener('click', addRider);
    }
    
    // Initialize remove buttons for existing riders
    document.querySelectorAll('.remove-rider').forEach(btn => {
        btn.addEventListener('click', removeRider);
    });
    
    // Form validation
    const bookingForm = document.getElementById('bookingForm');
    if (bookingForm) {
        bookingForm.addEventListener('submit', validateBookingForm);
    }
}

function addRider() {
    const container = document.getElementById('riders-container');
    if (!container) return;
    
    const riderCards = container.querySelectorAll('.rider-card');
    const maxRiders = parseInt(container.dataset.maxRiders || 10);
    
    if (riderCards.length >= maxRiders) {
        alert(`Maximum ${maxRiders} riders allowed per booking.`);
        return;
    }
    
    // Clone the first rider card template
    const template = document.getElementById('rider-template');
    if (!template) return;
    
    const newRider = template.content.cloneNode(true);
    const card = newRider.querySelector('.rider-card');
    
    // Update card header
    const headerSpan = card.querySelector('.card-header span');
    if (headerSpan) {
        headerSpan.textContent = `Rider #${riderCards.length + 1}`;
    }
    
    // Clear input values
    card.querySelectorAll('input, select').forEach(input => {
        input.value = '';
    });
    
    // Add remove button if not present
    if (!card.querySelector('.remove-rider')) {
        const header = card.querySelector('.card-header');
        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'btn btn-sm btn-danger remove-rider';
        removeBtn.textContent = 'Remove';
        removeBtn.addEventListener('click', removeRider);
        header.appendChild(removeBtn);
    }
    
    container.appendChild(card);
}

function removeRider(event) {
    const card = event.target.closest('.rider-card');
    if (!card) return;
    
    const container = document.getElementById('riders-container');
    const riderCount = container.querySelectorAll('.rider-card').length;
    
    if (riderCount <= 1) {
        alert('At least one rider is required.');
        return;
    }
    
    card.remove();
    
    // Renumber remaining riders
    container.querySelectorAll('.rider-card').forEach((card, index) => {
        const headerSpan = card.querySelector('.card-header span');
        if (headerSpan) {
            headerSpan.textContent = `Rider #${index + 1}`;
        }
    });
}

function validateBookingForm(event) {
    const form = event.target;
    const riders = form.querySelectorAll('.rider-card');
    
    // Check at least one rider
    if (riders.length === 0) {
        alert('Please add at least one rider.');
        event.preventDefault();
        return false;
    }
    
    // Validate each rider
    for (let i = 0; i < riders.length; i++) {
        const rider = riders[i];
        const name = rider.querySelector('[name*="name"]');
        const heightFeet = rider.querySelector('[name*="height_feet"]');
        const heightCm = rider.querySelector('[name*="height_cm"]');
        const weightLbs = rider.querySelector('[name*="weight_lbs"]');
        const weightKg = rider.querySelector('[name*="weight_kg"]');
        
        // Check required fields
        if (!name.value.trim()) {
            alert(`Please enter a name for Rider #${i + 1}`);
            name.focus();
            event.preventDefault();
            return false;
        }
        
        // Check height (either imperial or metric)
        const hasFeet = heightFeet && heightFeet.value;
        const hasCm = heightCm && heightCm.value;
        if (!hasFeet && !hasCm) {
            alert(`Please enter height for Rider #${i + 1} (either feet/inches or cm)`);
            if (heightFeet) heightFeet.focus();
            event.preventDefault();
            return false;
        }
        
        // Check weight (either lbs or kg)
        const hasLbs = weightLbs && weightLbs.value;
        const hasKg = weightKg && weightKg.value;
        if (!hasLbs && !hasKg) {
            alert(`Please enter weight for Rider #${i + 1} (either lbs or kg)`);
            if (weightLbs) weightLbs.focus();
            event.preventDefault();
            return false;
        }
    }
    
    return true;
}

// Helper function to format date
function formatDate(date) {
    return new Date(date).toLocaleDateString('en-US', {
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric'
    });
}

// Helper function to format time
function formatTime(time) {
    return new Date(`2000-01-01T${time}`).toLocaleTimeString('en-US', {
        hour: 'numeric',
        minute: '2-digit',
        hour12: true
    });
}

// Initialize tooltips
function initTooltips() {
    const tooltips = document.querySelectorAll('[data-toggle="tooltip"]');
    tooltips.forEach(tooltip => {
        new bootstrap.Tooltip(tooltip);
    });
}

// Handle AJAX errors
function handleAjaxError(xhr, status, error) {
    console.error('AJAX Error:', error);
    
    // Show error message to user
    const alert = document.createElement('div');
    alert.className = 'alert alert-danger alert-dismissible fade show';
    alert.role = 'alert';
    alert.innerHTML = `
        An error occurred. Please try again.
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    const container = document.querySelector('.container');
    if (container) {
        container.insertBefore(alert, container.firstChild);
    }
}

// Export functions for use in other scripts
window.ranchCalendar = {
    formatDate,
    formatTime,
    initTooltips
};