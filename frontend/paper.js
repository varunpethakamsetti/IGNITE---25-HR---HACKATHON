const API_URL =
    window.location.protocol.startsWith("http") &&
    window.location.port !== "5500" &&
    window.location.port !== "3000"
        ? window.location.origin
        : "http://127.0.0.1:5000";

const emptyState = document.getElementById("emptyState");
const paperSheet = document.getElementById("paperSheet");
const institutionInput = document.getElementById("institutionInput");
const durationInput = document.getElementById("durationInput");
const toggleAnswers = document.getElementById("toggleAnswers");
const downloadPdfBtn = document.getElementById("downloadPdfBtn");
const printBtn = document.getElementById("printBtn");

const paperInstitution = document.getElementById("paperInstitution");
const paperTitle = document.getElementById("paperTitle");
const metaSubject = document.getElementById("metaSubject");
const metaMarks = document.getElementById("metaMarks");
const metaClass = document.getElementById("metaClass");
const metaDuration = document.getElementById("metaDuration");
const metaDifficulty = document.getElementById("metaDifficulty");
const metaDate = document.getElementById("metaDate");
const questionsContainer = document.getElementById("questionsContainer");
const answerKeySection = document.getElementById("answerKeySection");
const answerKeyList = document.getElementById("answerKeyList");

function loadPaperData() {
    const raw =
        sessionStorage.getItem("generatedPaper") ||
        localStorage.getItem("generatedPaper");
    if (!raw) return null;
    try {
        return JSON.parse(raw);
    } catch {
        return null;
    }
}

const paperData = loadPaperData();

if (!paperData || !Array.isArray(paperData.questions) || paperData.questions.length === 0) {
    emptyState.hidden = false;
    paperSheet.hidden = true;
} else {
    emptyState.hidden = true;
    paperSheet.hidden = false;

    const subject = paperData.subject || "General";
    const className = paperData.className || "Course Examination";
    const difficulty = paperData.difficulty || "Medium";
    const computedMarks = paperData.questions.reduce(
        (sum, q) => sum + (Number(q.marks) || 1),
        0
    );
    const totalMarks = computedMarks;
    paperData.totalMarks = computedMarks;

    paperTitle.textContent = `${subject.toUpperCase()} — QUESTION PAPER`;
    metaSubject.textContent = subject;
    metaMarks.textContent = totalMarks;
    metaClass.textContent = className;
    metaDifficulty.textContent = difficulty;
    metaDate.textContent = new Date().toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });

    questionsContainer.replaceChildren();
    answerKeyList.replaceChildren();

    paperData.questions.forEach((question, index) => {
        const qDiv = document.createElement("div");
        qDiv.className = "exam-question";

        const row = document.createElement("div");
        row.className = "question-row";

        const qText = document.createElement("div");
        qText.className = "question-text";
        const qStrong = document.createElement("strong");
        qStrong.textContent = `Q${index + 1}. `;
        qText.appendChild(qStrong);
        qText.appendChild(
            document.createTextNode(
                question.question || question.text || "Question unavailable"
            )
        );

        const qMarks = document.createElement("div");
        qMarks.className = "question-marks";
        const marksVal = Number(question.marks) || 1;
        qMarks.textContent = `[${marksVal} Mark${marksVal === 1 ? "" : "s"}]`;

        row.appendChild(qText);
        row.appendChild(qMarks);
        qDiv.appendChild(row);

        let options = question.options;
        if (typeof options === "string") {
            try {
                options = JSON.parse(options);
            } catch {
                options = null;
            }
        }

        const hasArrayOpts = Array.isArray(options) && options.length > 0;
        const hasObjectOpts =
            options &&
            !Array.isArray(options) &&
            typeof options === "object" &&
            Object.keys(options).length > 0;

        if (hasArrayOpts || hasObjectOpts) {
            const optsGrid = document.createElement("div");
            optsGrid.className = "options-grid";

            if (hasArrayOpts) {
                options.forEach((opt, oIdx) => {
                    const optDiv = document.createElement("div");
                    const letter = String.fromCharCode(65 + oIdx);
                    const optText =
                        typeof opt === "object" && opt !== null
                            ? opt.text ?? opt.option ?? JSON.stringify(opt)
                            : opt;
                    optDiv.textContent = `(${letter}) ${optText}`;
                    optsGrid.appendChild(optDiv);
                });
            } else {
                Object.entries(options).forEach(([key, val]) => {
                    const optDiv = document.createElement("div");
                    const optText =
                        typeof val === "object" && val !== null
                            ? val.text ?? JSON.stringify(val)
                            : val;
                    optDiv.textContent = `(${key}) ${optText}`;
                    optsGrid.appendChild(optDiv);
                });
            }
            qDiv.appendChild(optsGrid);
        }

        questionsContainer.appendChild(qDiv);

        // Answer key item
        const ansItem = document.createElement("div");
        ansItem.className = "answer-item";
        const ansTitle = document.createElement("div");
        const ansStrong = document.createElement("strong");
        ansStrong.textContent = `Q${index + 1}. Answer: `;
        ansTitle.appendChild(ansStrong);
        ansTitle.appendChild(
            document.createTextNode(question.answer || "Refer to marking scheme.")
        );
        ansItem.appendChild(ansTitle);

        if (question.explanation) {
            const expDiv = document.createElement("div");
            expDiv.textContent = `Explanation: ${question.explanation}`;
            ansItem.appendChild(expDiv);
        }
        answerKeyList.appendChild(ansItem);
    });
}

institutionInput.addEventListener("input", () => {
    paperInstitution.textContent =
        institutionInput.value.trim().toUpperCase() || "INSTITUTIONAL EXAMINATION";
});

durationInput.addEventListener("input", () => {
    metaDuration.textContent = durationInput.value.trim() || "2 Hours";
});

toggleAnswers.addEventListener("change", () => {
    answerKeySection.hidden = !toggleAnswers.checked;
});

printBtn.addEventListener("click", () => {
    window.print();
});

downloadPdfBtn.addEventListener("click", async () => {
    if (!paperData) return;

    try {
        downloadPdfBtn.disabled = true;
        downloadPdfBtn.textContent = "Preparing PDF...";

        const response = await fetch(`${API_URL}/api/papers/download-pdf`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                institution:
                    institutionInput.value.trim() || "INSTITUTIONAL EXAMINATION",
                subject: paperData.subject,
                className: paperData.className,
                duration: durationInput.value.trim() || "2 Hours",
                totalMarks: paperData.totalMarks,
                includeAnswerKey: toggleAnswers.checked,
                questions: paperData.questions
            })
        });

        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            throw new Error(err.error || "PDF download failed");
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        const safeName = (paperData.subject || "question_paper")
            .replace(/[^a-zA-Z0-9_-]+/g, "_")
            .replace(/^_+|_+$/g, "");
        link.href = url;
        link.download = `${safeName || "question_paper"}_question_paper.pdf`;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    } catch (error) {
        console.error("PDF Download Error:", error);
        alert("Error downloading PDF: " + error.message);
    } finally {
        downloadPdfBtn.disabled = false;
        downloadPdfBtn.textContent = "Download PDF";
    }
});
