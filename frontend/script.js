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

        currentQuestions = data.questions.map((q) => ({ ...q }));
        currentMeta = {
            subject,
            className,
            topics,
            difficulty,
            questionType,
            totalMarks
        };

        renderReviewQuestions();
        result.style.display = "block";
        result.scrollIntoView({ behavior: "smooth" });

    } catch (error) {

        console.error("Question Generation Error:", error);

        alert("Error: " + error.message);

    } finally {

        // Reset button
        generateBtn.disabled = false;
        generateBtn.textContent = "Generate Questions";

        loading.hidden = true;
    }

});

let currentQuestions = [];
let currentMeta = null;

function parseOptionsValue(rawOptions) {
    let options = rawOptions;
    if (typeof options === "string") {
        try {
            options = JSON.parse(options);
        } catch {
            options = null;
        }
    }
    return options;
}

function renderReviewQuestions() {
    questionsDiv.replaceChildren();

    currentQuestions.forEach((question, index) => {
        const questionCard = document.createElement("div");
        questionCard.className = "question-card";

        // Top bar: title + marks + Replace / Remove buttons
        const topbar = document.createElement("div");
        topbar.className = "card-topbar";

        const heading = document.createElement("h4");
        const qType = question.questionType || (question.options ? "MCQ" : "Short Answer");
        const qDiff = question.difficulty || currentMeta?.difficulty || "Medium";
        heading.textContent = `Question ${index + 1} (${qType} • ${qDiff})`;
        heading.style.marginBottom = "0";
        topbar.appendChild(heading);

        const actions = document.createElement("div");
        actions.className = "card-actions";

        const marksLabel = document.createElement("span");
        marksLabel.textContent = "Marks:";
        marksLabel.style.fontSize = "12px";
        marksLabel.style.color = "#94a3b8";
        actions.appendChild(marksLabel);

        const marksInput = document.createElement("input");
        marksInput.type = "number";
        marksInput.min = "1";
        marksInput.className = "marks-input";
        marksInput.value = Number(question.marks) || 1;
        marksInput.addEventListener("input", () => {
            currentQuestions[index].marks = Math.max(1, parseInt(marksInput.value, 10) || 1);
        });
        actions.appendChild(marksInput);

        const replaceBtn = document.createElement("button");
        replaceBtn.type = "button";
        replaceBtn.className = "card-btn";
        replaceBtn.textContent = "↻ Replace";
        replaceBtn.addEventListener("click", async () => {
            try {
                replaceBtn.disabled = true;
                replaceBtn.textContent = "Replacing...";
                const excludeTexts = currentQuestions.map((q) => q.question || q.text || "");
                const resp = await fetch(`${API_URL}/api/questions/replace-one`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        subject: currentMeta?.subject || "General",
                        topic: currentMeta?.topics || "Unit 1",
                        difficulty: question.difficulty || currentMeta?.difficulty || "Medium",
                        questionType: qType,
                        marks: Number(question.marks) || 1,
                        syllabusText: uploadedSyllabusText,
                        excludeTexts
                    })
                });
                const resData = await resp.json();
                if (!resp.ok || !resData.success || !resData.question) {
                    throw new Error(resData.error || "Could not replace question");
                }
                currentQuestions[index] = resData.question;
                renderReviewQuestions();
            } catch (err) {
                alert("Error replacing question: " + err.message);
                replaceBtn.disabled = false;
                replaceBtn.textContent = "↻ Replace";
            }
        });
        actions.appendChild(replaceBtn);

        const removeBtn = document.createElement("button");
        removeBtn.type = "button";
        removeBtn.className = "card-btn danger";
        removeBtn.textContent = "✕ Remove";
        removeBtn.addEventListener("click", () => {
            currentQuestions.splice(index, 1);
            renderReviewQuestions();
        });
        actions.appendChild(removeBtn);

        topbar.appendChild(actions);
        questionCard.appendChild(topbar);

        // Editable question text
        const textArea = document.createElement("textarea");
        textArea.className = "question-edit-area";
        textArea.value = question.question || question.text || "";
        textArea.addEventListener("input", () => {
            currentQuestions[index].question = textArea.value;
            currentQuestions[index].text = textArea.value;
        });
        questionCard.appendChild(textArea);

        // Editable MCQ options if present
        const options = parseOptionsValue(question.options);
        if (Array.isArray(options) && options.length > 0) {
            options.forEach((option, optionIndex) => {
                const row = document.createElement("div");
                row.className = "option-edit-row";
                const letter = document.createElement("span");
                letter.textContent = `${String.fromCharCode(65 + optionIndex)}.`;
                const optInput = document.createElement("input");
                optInput.type = "text";
                optInput.value =
                    typeof option === "object" && option !== null
                        ? option.text ?? option.option ?? JSON.stringify(option)
                        : option;
                optInput.addEventListener("input", () => {
                    options[optionIndex] = optInput.value;
                    currentQuestions[index].options = options;
                });
                row.appendChild(letter);
                row.appendChild(optInput);
                questionCard.appendChild(row);
            });
        } else if (options && typeof options === "object" && Object.keys(options).length > 0) {
            Object.entries(options).forEach(([key, value]) => {
                const row = document.createElement("div");
                row.className = "option-edit-row";
                const letter = document.createElement("span");
                letter.textContent = `${key}.`;
                const optInput = document.createElement("input");
                optInput.type = "text";
                optInput.value =
                    typeof value === "object" && value !== null
                        ? value.text ?? JSON.stringify(value)
                        : value;
                optInput.addEventListener("input", () => {
                    options[key] = optInput.value;
                    currentQuestions[index].options = options;
                });
                row.appendChild(letter);
                row.appendChild(optInput);
                questionCard.appendChild(row);
            });
        }

        // Editable answer
        const ansRow = document.createElement("div");
        ansRow.className = "option-edit-row";
        const ansLabel = document.createElement("span");
        ansLabel.textContent = "Ans:";
        ansLabel.style.minWidth = "34px";
        const ansInput = document.createElement("input");
        ansInput.type = "text";
        ansInput.value = question.answer || "";
        ansInput.placeholder = "Answer / marking scheme";
        ansInput.addEventListener("input", () => {
            currentQuestions[index].answer = ansInput.value;
        });
        ansRow.appendChild(ansLabel);
        ansRow.appendChild(ansInput);
        questionCard.appendChild(ansRow);

        questionsDiv.appendChild(questionCard);
    });
}

const addCustomQuestionBtn = document.getElementById("addCustomQuestionBtn");
if (addCustomQuestionBtn) {
    addCustomQuestionBtn.addEventListener("click", () => {
        currentQuestions.push({
            question: "Enter your custom question here...",
            text: "Enter your custom question here...",
            questionType: "Short Answer",
            difficulty: currentMeta?.difficulty || "Medium",
            marks: 2,
            answer: "Refer to marking scheme."
        });
        renderReviewQuestions();
    });
}

const createPaperBtn = document.getElementById("createPaperBtn");
if (createPaperBtn) {
    createPaperBtn.addEventListener("click", () => {
        if (!currentQuestions.length) {
            alert("Please keep or add at least one question before creating the question paper.");
            return;
        }
        const computedTotal = currentQuestions.reduce(
            (sum, q) => sum + (Number(q.marks) || 1),
            0
        );
        const paperPayload = {
            subject: currentMeta?.subject || document.getElementById("subject").value.trim() || "General",
            className: currentMeta?.className || document.getElementById("className").value.trim() || "Course Examination",
            topics: currentMeta?.topics || document.getElementById("topics").value.trim() || "",
            difficulty: currentMeta?.difficulty || document.getElementById("difficulty").value || "Medium",
            questionType: currentMeta?.questionType || "Mixed",
            totalMarks: currentMeta?.totalMarks || computedTotal,
            questions: currentQuestions
        };
        const serialized = JSON.stringify(paperPayload);
        sessionStorage.setItem("generatedPaper", serialized);
        localStorage.setItem("generatedPaper", serialized);
        window.location.href = "paper.html";
    });
}