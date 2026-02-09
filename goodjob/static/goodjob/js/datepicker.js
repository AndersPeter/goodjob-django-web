document.addEventListener("DOMContentLoaded", function() {
    const deadlineInput = document.getElementById("{{ form.deadline.id_for_label }}");
    if (deadlineInput) {
        deadlineInput.type = "datetime-local"; 
    }
});
