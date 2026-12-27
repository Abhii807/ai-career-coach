
// AI Mock Interview & Resume Analyzer

document.addEventListener("DOMContentLoaded", function () {

    console.log("AI Career Coach Loaded Successfully!");

    // Resume upload validation
    const resumeInput = document.querySelector(
        'input[name="resume"]'
    );

    if (resumeInput) {

        resumeInput.addEventListener("change", function () {

            const file = this.files[0];

            if (!file) return;

            if (!file.name.toLowerCase().endsWith(".pdf")) {

                alert("Please upload only PDF files.");

                this.value = "";

                return;
            }

            if (file.size > 5 * 1024 * 1024) {

                alert("File size must be less than 5 MB.");

                this.value = "";

                return;
            }

            console.log("Resume selected:", file.name);

        });

    }

    // Interview answer validation
    const interviewForm = document.querySelector(
        'form:has(textarea[name^="answer_"])'
    );

    if (interviewForm) {

        interviewForm.addEventListener("submit", function (event) {

            const answers = this.querySelectorAll(
                'textarea[name^="answer_"]'
            );

            let hasAnswer = false;

            answers.forEach(function (answer) {

                if (answer.value.trim() !== "") {
                    hasAnswer = true;
                }

            });

            if (!hasAnswer) {

                event.preventDefault();

                alert("Please answer at least one question.");

            }

        });

    }

});
