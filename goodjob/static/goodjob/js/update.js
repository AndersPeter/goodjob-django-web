document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".status-option").forEach(link => {
        link.addEventListener("click", function (e) {
            e.preventDefault();
            const jobId = this.dataset.jobId;
            const status = this.dataset.status;

            fetch(`/jobs/${jobId}/status/`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value
                },
                body: `status=${status}`
            })
            .then(res => res.json())
            .then(data => {
                if (data.success) {
                    document.getElementById(`statusDropdown${jobId}`).textContent = data.status_display;
                } else {
                    alert(data.error || "Could not update status");
                }
            })
            .catch(err => console.error(err));
        });
    });

    document.querySelectorAll(".star-rating").forEach(container => {
        const jobId = container.dataset.jobId;
        const stars = container.querySelectorAll(".star");
        const form = document.getElementById(`rating-form-${jobId}`);
        const scoreInput = document.getElementById(`rating-score-${jobId}`);

        let currentScore = parseInt(scoreInput.value) || 0;

        const updateStars = (value) => {
            stars.forEach(star => {
                const val = parseInt(star.dataset.value);
                star.classList.toggle("selected", val <= value);
                star.style.color = val <= value ? "gold" : "lightgray";
            });
        };

        updateStars(currentScore);

        stars.forEach(star => {
            const val = parseInt(star.dataset.value);

            star.addEventListener("mouseenter", () => {
                stars.forEach(s => s.style.color = parseInt(s.dataset.value) <= val ? "gold" : "lightgray");
            });

            star.addEventListener("mouseleave", () => {
                updateStars(currentScore);
            });

            star.addEventListener("click", () => {
                if (!form) return; 

                currentScore = val; 
                scoreInput.value = currentScore;
                updateStars(currentScore);

                fetch(form.action, {
                    method: "POST",
                    headers: {
                        "X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value,
                        "Content-Type": "application/x-www-form-urlencoded"
                    },
                    body: `score=${currentScore}`
                })
                .then(res => res.json())
                .then(data => {
                    if (!data.success) {
                        alert(data.error || "Failed to save rating.");
                    }
                })
                .catch(err => console.error(err));
            });
        });
    });
});
