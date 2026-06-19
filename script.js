const API_BASE = "http://127.0.0.1:8000";

// ================= UI STATE =================

function updateUI() {
    const token = localStorage.getItem("token");

    const authSection = document.getElementById("authSection");
    const dashboard = document.getElementById("dashboard");

    if (token) {
        authSection.classList.add("hidden");
        dashboard.classList.remove("hidden");
        loadStats();
    } else {
        authSection.classList.remove("hidden");
        dashboard.classList.add("hidden");
    }
}

// ================= AUTH =================

async function signup() {
    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    const msgBox = document.getElementById("authMessage");

    if (!email || !password) {
        msgBox.innerText = "Enter email and password.";
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/signup`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ email, password })
        });

        const data = await response.json();
        msgBox.innerText = data.message || data.detail || "Unexpected error.";

    } catch {
        msgBox.innerText = "Server connection failed.";
    }
}

async function login() {
    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    const msgBox = document.getElementById("authMessage");

    try {
        const response = await fetch(`${API_BASE}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ email, password })
        });

        const data = await response.json();

        if (data.access_token) {
            localStorage.setItem("token", data.access_token);
            msgBox.innerText = "Login successful 🚀";
            updateUI();
        } else {
            msgBox.innerText = data.detail || "Login failed.";
        }

    } catch {
        msgBox.innerText = "Server connection failed.";
    }
}

function logout() {
    localStorage.removeItem("token");
    document.getElementById("authMessage").innerText = "Logged out.";
    updateUI();
}

// ================= FILE UPLOAD FEEDBACK =================

document.addEventListener("DOMContentLoaded", () => {
    updateUI();

    document.getElementById("resumeFile").addEventListener("change", function () {
        const fileName = this.files[0]?.name;
        const fileText = document.getElementById("fileName");

        if (fileName) {
            fileText.innerText = "Uploaded: " + fileName + " ✅";
        }
    });
});

// ================= ANALYZE =================

async function analyzeResume() {

    const token = localStorage.getItem("token");
    if (!token) {
        alert("Please login first.");
        return;
    }

    const fileInput = document.getElementById("resumeFile");
    const jobDescription = document.getElementById("jobDescription").value;
    const analyzeBtn = document.querySelector(".analyze-btn");

    if (!fileInput.files.length) {
        alert("Please upload a resume.");
        return;
    }

    if (!jobDescription.trim()) {
        alert("Please enter a job description.");
        return;
    }

    const resultSection = document.getElementById("result");
    const scoreElement = document.getElementById("score");
    const matchedList = document.getElementById("matched");
    const missingList = document.getElementById("missing");

    analyzeBtn.innerText = "Analyzing...";
    analyzeBtn.disabled = true;

    scoreElement.innerText = "0%";
    resultSection.classList.remove("hidden");

    const formData = new FormData();
    formData.append("resume", fileInput.files[0]);
    formData.append("job_description", jobDescription);

    try {

        const response = await fetch(`${API_BASE}/analyze`, {
            method: "POST",
            headers: { "Authorization": "Bearer " + token },
            body: formData
        });

        if (response.status === 401) {
            alert("Session expired. Please login again.");
            logout();
            return;
        }

        const data = await response.json();
        const finalScore = data.match_score || 0;

        animateScore(finalScore);

        matchedList.innerHTML = "";
        missingList.innerHTML = "";

        data.matched_skills?.forEach(skill => {
            const li = document.createElement("li");
            li.innerText = skill;
            li.classList.add("matched");
            matchedList.appendChild(li);
        });

        data.missing_skills?.forEach(skill => {
            const li = document.createElement("li");
            li.innerText = skill;
            li.classList.add("missing");
            missingList.appendChild(li);
        });

        resultSection.scrollIntoView({ behavior: "smooth" });

        loadStats();

    } catch {
        alert("Error connecting to server.");
    }

    analyzeBtn.innerText = "Analyze Resume 🚀";
    analyzeBtn.disabled = false;
}

// ================= SCORE =================

function animateScore(target) {

    const scoreElement = document.getElementById("score");
    const circle = document.querySelector(".score-circle");
    const insight = document.getElementById("insight");

    let current = 0;
    let color;
    let message;

    if (target >= 75) {
        color = "#22c55e";
        message = "Excellent alignment 🚀 Strong job readiness.";
    } else if (target >= 50) {
        color = "#facc15";
        message = "Moderate alignment ⚡ Improve missing skills.";
    } else {
        color = "#ef4444";
        message = "Low alignment ❗ Significant skill gaps detected.";
    }

    insight.innerText = message;

    const interval = setInterval(() => {
        if (current >= target) {
            clearInterval(interval);
        } else {
            current++;
            scoreElement.innerText = current + "%";
            circle.style.background =
                `conic-gradient(${color} ${current}%, #1e293b ${current}%)`;
        }
    }, 8);
}

// ================= STATS =================

async function loadStats() {

    const token = localStorage.getItem("token");
    if (!token) return;

    try {
        const response = await fetch(`${API_BASE}/my-analyses`, {
            headers: { "Authorization": "Bearer " + token }
        });

        if (!response.ok) return;

        const data = await response.json();
        if (!Array.isArray(data)) return;

        const total = data.length;
        const scores = data.map(item => item.final_score || 0);

        const best = total ? Math.max(...scores) : 0;
        const avg = total
            ? (scores.reduce((a, b) => a + b, 0) / total).toFixed(1)
            : 0;

        document.getElementById("totalAnalyses").innerText = total;
        document.getElementById("bestScore").innerText = best + "%";
        document.getElementById("avgScore").innerText = avg + "%";

    } catch {
        console.log("Stats load failed.");
    }
}