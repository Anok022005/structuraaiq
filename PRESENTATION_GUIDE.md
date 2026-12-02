# Structura — Mini Project Presentation Guide for "Mam"

> **Project Title:** Structura — AI-Powered Construction Management and Progress Tracking System  
> **Tagline:** Build Smarter. Track Better. Deliver On Time.  
> **Scope:** 4-Member Team | 2–3 Week MVP

---

## 🎯 1. The 30-Second Opening Pitch
> *"Good morning Mam. Traditional construction projects rely on manual spreadsheets and periodic meetings, which causes small delays—like a 3-day cement shortage or worker deficit—to go unnoticed until the final milestone is already ruined.*  
>  
> *We built **Structura**, a centralized construction management platform with an integrated **Machine Learning Delay-Risk Engine**. It continuously monitors project schedules, materials, and worker allocation to forecast delay risks early, explain the exact root causes, and prescribe practical management actions before minor delays turn into major financial losses."*

---

## 👥 2. 4-Member Team Role Division

| Team Member | Presentation Part | Focus Area |
|---|---|---|
| **Member 1** | Introduction & Problem Statement | Traditional spreadsheets vs Structura, UI/UX SaaS dashboard, S-Curve & Gantt schedule view. |
| **Member 2** | Backend Architecture & EVM | FastAPI REST APIs, SQLite/PostgreSQL schema, Earned Value Management (SPI, CPI, PV, EV, AC), Reports. |
| **Member 3** | AI/ML Engine & IEEE Research | Synthetic dataset (2,000 tasks), Random Forest model, Explainability factors, Baseline comparison (+39.4% gain). |
| **Member 4** | What-If Simulator & Live Demo | Running the live demo scenario, dependency ripple simulation, PDF exports, and future scope. |

---

## 📋 3. Step-by-Step Live Demo Flow (5 Minutes)

### Step 1: Open the Executive Dashboard
* **Action:** Go to `http://127.0.0.1:8000`.
* **What to explain:** Show the active project (*3-Floor Academic Science Block*), the planned vs actual **S-Curve chart**, and the EVM indicators:
  * **SPI (Schedule Performance Index):** 0.88 (indicates project is running behind schedule).
  * **CPI (Cost Performance Index):** 0.94 (indicates slight budget pressure).

### Step 2: Show the Baseline Tasks
* **Action:** Navigate to **Tasks & Schedule**.
* **What to explain:** Show the task list:
  * *Task #1: Subsurface Soil Excavation* is 100% completed (Low Risk).
  * *Task #2: Ground Floor Column Shuttering* is currently at 25% progress.

### Step 3: Trigger the Demo Perturbation
* **Action:** Click **"Live Demo: Simulate Column Delay"** in the top bar.
* **What to explain:** *"Mam, on Day 18, our site supervisor logs that progress is only 25% instead of the planned 70%, and our Grade 53 cement delivery from UltraTech is delayed by 3 days."*

### Step 4: Show the AI Delay Risk Radar
* **Action:** App automatically switches to **AI Risk Center**.
* **What to explain:** 
  1. The system immediately escalates the activity to **High Risk (Score: 85/100)** and projects **+4.5 days of delay**.
  2. **Explainability Box:** Point to the breakdown:
     * *Schedule Deficit:* 45% lag behind expected trajectory.
     * *Material Supply Chain:* Cement delayed by 3 days.
     * *Manpower Deficit:* Crew size at 6/10 masons.
  3. **Prescribed Recommendations:** Read the concrete suggestion:
     * *"Contact supplier to expedite shipment or source critical cement locally within 24-48 hours."*
     * *"Reallocate 3-5 workers from non-critical activities to restore planned crew size."*

### Step 5: Run the What-If Simulator
* **Action:** Navigate to **What-If Simulator**.
* **What to explain:** Select *Ground Floor Column Shuttering* with +5 days delay. Click **"Run Cascade Simulation"**.
* Show that because *First Floor Slab Reinforcement* depends on the columns, it is pushed back, causing the entire building handover date to slip by 5 days with an estimated **$75,000 overhead cost exposure**.

### Step 6: Present the IEEE Research Benchmark
* **Action:** Click **IEEE Benchmark**.
* **What to explain:** Present the research question and empirical table:
  * Traditional rule-based schedule check achieves **39.6% Accuracy**.
  * Structura's Random Forest model achieves **79.0% Accuracy** (**+39.4% improvement**).
  * Feature importance proves that **Progress Gap** and **Material Delays** are the strongest early indicators.

### Step 7: Export the Project Audit
* **Action:** Click **Reports & Exports** and show the on-screen printable preview and the downloadable **PDF / CSV**.

---

## ❓ 4. Likely Questions from "Mam" & How to Answer

### Q1: *"Where did you get the dataset for training your AI model?"*
> **Answer:** *"For this MVP, we synthesized a realistic dataset of 2,000 civil engineering tasks based on empirical construction management distributions (durations between 5–60 days, S-curve progression curves, supply lead times, and weather factors). This ensures reproducible research metrics while avoiding confidentiality restrictions of proprietary construction firms. Real-company data validation is noted as immediate future work."*

### Q2: *"Why didn't you use Computer Vision or Drone cameras to detect progress?"*
> **Answer:** *"That was an intentional engineering decision based on scope and reliability (Section 2 & 15 of our project guide). Computer vision and drones require expensive site hardware and are easily disrupted by lighting or occlusion. By focusing first on a robust, software-based scheduling and resource ML engine, we guarantee a 100% working, measurable decision-support system that can easily accept image inputs as a future plugin."*

### Q3: *"How does the system calculate SPI and CPI?"*
> **Answer:** *"We implement standard Project Management Institute (PMI) Earned Value Management formulas:*  
> * *EV (Earned Value) = Planned Cost × Actual Progress %*  
> * *PV (Planned Value) = Planned Expenditure to date*  
> * *AC (Actual Cost) = Total expenses recorded*  
> * *SPI = EV / PV (Values < 1.0 indicate schedule delay)*  
> * *CPI = EV / AC (Values < 1.0 indicate cost overrun)*"*

### Q4: *"Can a contractor change the project budget or deadline?"*
> **Answer:** *"No, Mam. We enforce strict role-based access control. Contractors can only update progress on their assigned tasks and report blockers. Only the Project Manager and Administrator have permission to alter budgets, baseline dates, or approve expenses."*
