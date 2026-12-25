const API_URL =
    window.location.protocol.startsWith("http") &&
    window.location.port !== "5500" &&
    window.location.port !== "3000"
        ? window.location.origin
        : "http://127.0.0.1:5000";

// HTML Elements
const paperForm = document.getElementById("paperForm");
const generateBtn = document.getElementById("generateBtn");
const loading = document.getElementById("loading");
const result = document.getElementById("result");
const questionsDiv = document.getElementById("questions");

const syllabusFileInput = document.getElementById("syllabusFile");
const uploadSyllabusBtn = document.getElementById("uploadSyllabusBtn");
const clearSyllabusBtn = document.getElementById("clearSyllabusBtn");
const syllabusStatus = document.getElementById("syllabusStatus");
const syllabusPreview = document.getElementById("syllabusPreview");

let uploadedSyllabusText = "";
let uploadedSyllabusUnits = [];

async function extractSyllabusFile() {
    const file = syllabusFileInput?.files?.[0];
    if (!file) {
        alert("Please choose a syllabus file (PDF, TXT, MD, or CSV) first.");
        return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("mode", "syllabus");

    try {
        uploadSyllabusBtn.disabled = true;
        uploadSyllabusBtn.textContent = "Extracting...";
        syllabusStatus.hidden = false;
        syllabusStatus.textContent = `Reading ${file.name}...`;

        const response = await fetch(`${API_URL}/api/upload`, {
            method: "POST",
            body: formData
        });
        const data = await response.json();

        if (!response.ok || data.error) {
            throw new Error(data.error || "Failed to extract syllabus");
        }

        uploadedSyllabusText = data.rawText || "";
        uploadedSyllabusUnits = Array.isArray(data.units) ? data.units : [];

        const subjectInput = document.getElementById("subject");
        const topicsInput = document.getElementById("topics");

        if (data.subject) {
            subjectInput.value = data.subject;
        }
        if (uploadedSyllabusUnits.length > 0) {
            topicsInput.value = uploadedSyllabusUnits.join(", ");
        }

        syllabusStatus.textContent = `Loaded "${data.fileName}" — Subject: ${data.subject || "General"} (${uploadedSyllabusUnits.length} unit(s)/topic(s) extracted).`;
        syllabusPreview.replaceChildren();
        uploadedSyllabusUnits.forEach((unit) => {
            const chip = document.createElement("span");
            chip.className = "unit-chip";
            chip.textContent = unit;
            syllabusPreview.appendChild(chip);
        });
        syllabusPreview.hidden = uploadedSyllabusUnits.length === 0;
        clearSyllabusBtn.hidden = false;
    } catch (error) {
        console.error("Syllabus Upload Error:", error);
        syllabusStatus.hidden = false;
        syllabusStatus.textContent = `Error: ${error.message}`;
    } finally {
        uploadSyllabusBtn.disabled = false;
        uploadSyllabusBtn.textContent = "Extract Syllabus";
    }
}

if (uploadSyllabusBtn) {
    uploadSyllabusBtn.addEventListener("click", extractSyllabusFile);
}
if (syllabusFileInput) {
    syllabusFileInput.addEventListener("change", () => {
        if (syllabusFileInput.files?.length) {
            extractSyllabusFile();
        }
    });
}
if (clearSyllabusBtn) {
    clearSyllabusBtn.addEventListener("click", () => {
        syllabusFileInput.value = "";
        uploadedSyllabusText = "";
        uploadedSyllabusUnits = [];
        syllabusStatus.hidden = true;
        syllabusStatus.textContent = "";
        syllabusPreview.replaceChildren();
        syllabusPreview.hidden = true;
        clearSyllabusBtn.hidden = true;
    });
}

// Generate Question Paper
paperForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    // Get form values
    const subject = document.getElementById("subject").value.trim();
    const className = document.getElementById("className").value.trim();
    const topics = document.getElementById("topics").value.trim();
    const difficulty = document.getElementById("difficulty").value;
    const questionType = document.getElementById("questionType")?.value || "Mixed";

    const totalMarks = parseInt(
        document.getElementById("totalMarks").value,
        10
    );

    // Validate inputs
    if (!subject || !className || !topics || !difficulty || !totalMarks) {
        alert("Please fill all required fields.");
        return;
    }

    // Prepare backend request
    const count = 5;
    const requestData = {
        subject: subject,
        unit: className,
        topic: topics,
        difficulty: difficulty,
        questionType: questionType,
        totalMarks: totalMarks,
        count: count,
        marks: Math.max(1, Math.round(totalMarks / count)),
        syllabusText: uploadedSyllabusText,
        syllabusUnits: uploadedSyllabusUnits
    };

    try {

        // Loading state
        generateBtn.disabled = true;
        generateBtn.textContent = "Generating...";
        loading.hidden = false;

        result.style.display = "none";
        questionsDiv.replaceChildren();

        // Send request to Flask backend
        const response = await fetch(
            `${API_URL}/generate-ai-questions`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(requestData)
            }
        );

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(
                data.error || "Question generation failed"
            );
        }

        if (!Array.isArray(data.questions) || data.questions.length === 0) {
            throw new Error("No questions received from server.");
        }

        const paperPayload = {
            subject,
            className,
            topics,
            difficulty,
            questionType,
            totalMarks,
            questions: data.questions
        };
        const serialized = JSON.stringify(paperPayload);
        sessionStorage.setItem("generatedPaper", serialized);
        localStorage.setItem("generatedPaper", serialized);

        window.location.href = "paper.html";
        return;

        // Display generated questions (fallback if redirect is blocked)
        data.questions.forEach((question, index) => {

            const questionCard = document.createElement("div");
            questionCard.className = "question-card";

            // Question heading
            const questionText = question.question || question.text || "Question unavailable";
            const heading = document.createElement("h4");
            heading.textContent = `Question ${index + 1}: ${questionText}`;
            questionCard.appendChild(heading);

            // Question metadata
            const meta = document.createElement("p");
            meta.style.color = "#94a3b8";
            meta.style.fontSize = "13px";
            const qType = question.questionType || (question.options ? "MCQ" : "Short Answer");
            const qDiff = question.difficulty || difficulty;
            const qMarks = question.marks ?? 1;
            meta.textContent = `Type: ${qType} | Difficulty: ${qDiff} | Marks: ${qMarks}`;
            questionCard.appendChild(meta);

            // Parse options if provided
            let options = question.options;
            if (typeof options === "string") {
                try {
                    options = JSON.parse(options);
                } catch {
                    options = null;
                }
            }

            const hasArrayOptions = Array.isArray(options) && options.length > 0;
            const hasObjectOptions =
                options &&
                !Array.isArray(options) &&
                typeof options === "object" &&
                Object.keys(options).length > 0;

            if (hasArrayOptions || hasObjectOptions) {
                const optionsTitle = document.createElement("p");
                optionsTitle.textContent = "Options:";
                questionCard.appendChild(optionsTitle);

                if (hasArrayOptions) {
                    options.forEach((option, optionIndex) => {
                        const optionElement = document.createElement("p");
                        const letter = String.fromCharCode(65 + optionIndex);
                        const optionText =
                            typeof option === "object" && option !== null
                                ? option.text ?? option.option ?? JSON.stringify(option)
                                : option;
                        optionElement.textContent = `${letter}. ${optionText}`;
                        questionCard.appendChild(optionElement);
                    });
                } else {
                    Object.entries(options).forEach(([key, value]) => {
                        const optionElement = document.createElement("p");
                        const optionText =
                            typeof value === "object" && value !== null
                                ? value.text ?? JSON.stringify(value)
                                : value;
                        optionElement.textContent = `${key}. ${optionText}`;
                        questionCard.appendChild(optionElement);
                    });
                }
            }

            // Correct answer
            const answer = document.createElement("p");
            answer.textContent = `Answer: ${question.answer || "Refer to marking scheme."}`;
            questionCard.appendChild(answer);

            // Explanation (if available)
            if (question.explanation) {
                const explanation = document.createElement("p");
                explanation.textContent = `Explanation: ${question.explanation}`;
                questionCard.appendChild(explanation);
            }

            // Add question card
            questionsDiv.appendChild(questionCard);

        });

        // Show results
        result.style.display = "block";
        result.scrollIntoView({ behavior: "smooth" });

    } catch (error) {

        console.error("Question Generation Error:", error);

        alert("Error: " + error.message);

    } finally {

        // Reset button
        generateBtn.disabled = false;
        generateBtn.textContent = "Generate Question Paper";

        loading.hidden = true;
    }

});