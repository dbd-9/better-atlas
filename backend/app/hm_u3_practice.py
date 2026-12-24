"""Atlas-authored Unit 3 practice projects (DeepSeek).

Four distinct project-management scenarios with credible calendars, resources,
rates, dependencies, cost constraints, outputs and assessment checks:
school network upgrade, cinema booking platform, hospital appointments system
and retail stock-management rollout. Each is a complete HoldMyHand pack with
PID, schedule (Gantt/resources/cost), checkpoint report and sponsor email,
progressive teaching frames, rubric grading and offline data. These are authored
practice scenarios: no Pearson attribution, official examiner judgement, band
estimate or grade guarantee applies.
"""
from __future__ import annotations

from typing import Any

from . import hm_teaching as ht
from .gantt_engine import analyse_budget, compute_project

PACK_VERSION = "hm-pack-2"
LESSON_VERSION = "2026-12-22.2"
U3_ACTS = ["u3-a1-pid", "u3-a2-planning", "u3-a3-checkpoint", "u3-a4-email"]
A_PID, A_PLAN, A_CHECK, A_EMAIL = U3_ACTS

NO_OFFICIAL_NOTE = (
    "Atlas-authored practice project. No official Pearson mark scheme, examiner report, band estimate "
    "or grade guarantee applies; feedback compares your saved work with the reviewed scenario rules only."
)


def _long(iso: str) -> str:
    return ht._long_date(iso)


def _req(key: str, title: str, page: int, quote: str, description: str, acts: list[str]) -> dict[str, Any]:
    return {"id": f"req-u3-{key}", "title": title, "page": page, "quote": quote, "description": description, "activity_ids": acts, "annotation_ids": []}


def _resource(rid: str, name: str, role: str, rate: float) -> dict[str, Any]:
    return {"id": rid, "name": name, "role": role, "rate_per_hour": float(rate)}


def _task(tid: str, name: str, resource_ids: list[str], work_hours: float, predecessors: list[str], allowed: list[str], hours_by_resource: dict[str, float] | None = None, **extra: Any) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": tid, "name": name, "resource_ids": resource_ids, "work_hours": work_hours,
        "predecessors": [{"id": p, "type": "FS", "lag": 0} for p in predecessors],
        "allowed_resource_ids": allowed, "hours_by_resource": hours_by_resource or {rid: work_hours for rid in allowed},
    }
    out.update(extra)
    return out


def _spec_school() -> dict[str, Any]:
    return {
        "id": "u3-practice-school-network", "family_id": "u3-school-network", "family_title": "School network upgrade",
        "title": "Unit 3 · Atlas practice — School network upgrade", "paper_code": "ATLAS-U3-NET",
        "client": "Oakfield Academy Trust", "sponsor": "Priya Nair", "sponsor_role": "Head of Trust Operations",
        "company": "NorthBridge IT Solutions", "project_name": "School campus network upgrade — phase 1",
        "start_date": "2024-09-02", "deadline": "2024-11-22", "budget": 24000.0,
        "resources": [
            _resource("r-pm", "You", "Project Manager", 38),
            _resource("r-snw", "Tom Okafor", "Senior Network Engineer", 36),
            _resource("r-jnw1", "Leah Patel", "Junior Network Engineer", 24),
            _resource("r-jnw2", "Marcus Reid", "Junior Network Engineer", 24),
        ],
        "tasks": [
            _task("t1", "Project initiation and PID", ["r-pm"], 16, [], ["r-pm"], {"r-pm": 16}),
            _task("t2", "Requirements and network design", ["r-pm"], 24, ["t1"], ["r-pm"], {"r-pm": 24}),
            _task("t3", "Install and configure core switch and server", ["r-snw"], 64, ["t2"], ["r-snw"], {"r-snw": 64}),
            _task("t4", "Install cabling and 24 wireless access points", ["r-snw"], 60, ["t3"], ["r-snw", "r-jnw1", "r-jnw2"], {"r-snw": 60, "r-jnw1": 84, "r-jnw2": 84}),
            _task("t5", "Configure VLANs, firewall and web filtering", ["r-snw"], 40, ["t3"], ["r-snw"], {"r-snw": 40}),
            _task("t6", "Classroom device and Wi-Fi testing", ["r-jnw1"], 56, ["t4", "t5"], ["r-jnw1", "r-jnw2", "r-snw"], {"r-jnw1": 56, "r-jnw2": 56, "r-snw": 40}),
            _task("t7", "Staff training and handover", ["r-pm"], 16, ["t6"], ["r-pm"], {"r-pm": 16}),
            _task("t8", "Go-live and closure", [], 0, ["t7"], [], {}, milestone=True),
        ],
        "cost_items": [
            {"id": "e1", "name": "Core network switch", "amount": 4200.0, "task_id": "t3"},
            {"id": "e2", "name": "School server", "amount": 3800.0, "task_id": "t3"},
            {"id": "e3", "name": "Cat6 cabling and cabinets", "amount": 6000.0, "task_id": "t4"},
            {"id": "e4", "name": "Wireless access points (24)", "amount": 2280.0, "task_id": "t4"},
        ],
        "anchor": {"task_id": "t3", "task_name": "Install and configure core switch and server", "resource_id": "r-snw", "resource_name": "Tom Okafor", "role": "Senior Network Engineer", "next_task_id": "t4", "next_task_name": "Install cabling and wireless access points", "milestone_task_id": "t8", "equipment_name": "Core switch and server", "points": 8, "point_type": "complex", "hours_per_point": 8},
        "benefits": ["provide reliable Wi-Fi across every classroom", "keep students safe with filtered internet access", "reduce lesson disruption from network faults", "support online assessment and digital learning"],
        "requirements": ["upgrade the core switch and school server", "install structured cabling to 24 classrooms", "deploy 24 wireless access points", "configure VLANs, firewall rules and web filtering", "test classroom devices and Wi-Fi coverage"],
        "deliverables": ["Core switch and school server installed and configured", "Structured cabling and 24 wireless access points", "VLAN, firewall and filtering configuration", "Tested classroom devices and staff training handover"],
        "scope_aim": "Upgrade the campus network so every classroom has reliable, filtered Wi-Fi and staff can teach without network disruption.",
        "constraints": [
            {"item": f"Budget is £{24000:,.0f} including equipment and labour.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed constraint."},
            {"item": f"Work starts {_long('2024-09-02')} and must finish by {_long('2024-11-22')}.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed deadline."},
            {"item": "Staff work five days a week, eight hours a day.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Basis for the calendar."},
        ],
        "risks": [
            {"risk": "Cabling delivery is delayed and blocks installation.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "response": "Order cabling in week 1 and track delivery milestones."},
            {"risk": "Senior Network Engineer is absent during configuration.", "probability": "Medium (3)", "impact": "Medium (2)", "severity": "Medium (6)", "response": "Cross-train the junior engineers and document configuration steps."},
            {"risk": "A firewall misconfiguration exposes students after go-live.", "probability": "Low (2)", "impact": "High (3)", "severity": "Medium (6)", "response": "Peer-review rules and keep a rollback configuration ready."},
        ],
        "stakeholders": [
            {"stakeholder": "Priya Nair / Oakfield Academy Trust", "responsibility": "Sponsor, budget approval, acceptance sign-off"},
            {"stakeholder": "Teachers and students", "responsibility": "Users of classroom Wi-Fi and online learning"},
            {"stakeholder": "School IT support", "responsibility": "Day-to-day operation and first-line support"},
            {"stakeholder": "Project team", "responsibility": "Design, install, configure and test the network"},
        ],
        "quality_gates": ["Requirements sign-off", "Network design review", "Configuration review", "Classroom Wi-Fi and filtering test", "Handover acceptance sign-off"],
        "part_b_issues": {
            "issue_1": {"title": "Cabling delivery delay", "detail": "Delivery of the structured cabling was delayed by 3 days.", "keywords": ["cabling", "3 day", "three day", "deliver"]},
            "issue_2": {"title": "Junior Network Engineer absence", "detail": "Junior Network Engineer Leah Patel was absent during weeks 2 and 3.", "keywords": ["leah", "patel", "junior network", "absent", "absence"]},
            "issue_3": {"title": "Firewall rule incident after go-live", "detail": "After go-live a misconfigured firewall rule blocked lesson resources for 5 days while the rule was reviewed and fixed.", "keywords": ["firewall", "5 day", "five day", "security", "rule", "shutdown"]},
            "overlap_note": "The delays affect different tasks and may overlap; do not simply add them.",
            "absent_person": "Leah Patel", "absent_role": "Junior Network Engineer", "senior_person": "Tom Okafor",
        },
        "checkpoint_products": [
            {"product": "Core switch and server", "work": "Installed and configured by Tom Okafor; cabling delayed by 3 days.", "status": "Complete"},
            {"product": "Cabling and wireless access points", "work": "Cabling delivered late; access points installed after delivery.", "status": "Complete with delay"},
            {"product": "VLANs, firewall and filtering", "work": "Configured and tested; a firewall rule blocked resources for 5 days after go-live and was corrected.", "status": "Corrected"},
        ],
        "checkpoint_lessons": [
            {"lesson": "Order long-lead cabling early and track delivery milestones.", "cause": "Supplier delivered cabling 3 days late.", "impact": "Installation of access points started late.", "transfer": "Add supplier lead times to the next project plan."},
            {"lesson": "Cross-train junior engineers on configuration.", "cause": "Leah Patel was absent in weeks 2 and 3.", "impact": "Configuration tasks were reallocated.", "transfer": "Pair junior and senior engineers on the next rollout."},
            {"lesson": "Peer-review firewall rules before go-live.", "cause": "A misconfigured firewall rule blocked lesson resources.", "impact": "Five days of disruption after go-live.", "transfer": "Add a firewall rule review gate and rollback check."},
        ],
        "email_benefits_keywords": ["wi-fi", "wifi", "filtered", "classroom", "learning"],
        "booklet_rules": [
            f"Budget: £24,000. Start {_long('2024-09-02')}; deadline {_long('2024-11-22')}.",
            "Working calendar: five days a week, eight hours a day. Weekends add no labour hours.",
            "Senior Network Engineer £36/hour; Junior Network Engineer £24/hour; Project Manager £38/hour.",
            "Core switch and server installation: 8 complex function points × 8 hours = 64 hours.",
            "Cabling and access points: 12 general function points; Senior Network Engineer 5 h/point (60 h) or Junior 7 h/point (84 h).",
            "Testing: 8 general function points; Junior 7 h/point (56 h) or Senior 5 h/point (40 h).",
            "Part B: cabling delayed 3 days; Leah Patel (Junior Network Engineer) absent weeks 2–3; firewall rule incident after go-live caused a 5-day disruption.",
        ],
        "bundle": "school-network",
    }


def _spec_cinema() -> dict[str, Any]:
    return {
        "id": "u3-practice-cinema-platform", "family_id": "u3-cinema-platform", "family_title": "Cinema booking platform",
        "title": "Unit 3 · Atlas practice — Cinema booking platform", "paper_code": "ATLAS-U3-CINEMA",
        "client": "Beacon Arts Centre", "sponsor": "Marcus Bell", "sponsor_role": "Venue Director",
        "company": "BrightPixel Software", "project_name": "Cinema booking platform — phase 1",
        "start_date": "2025-01-06", "deadline": "2025-04-11", "budget": 18000.0,
        "resources": [
            _resource("r-pm", "You", "Project Manager", 40),
            _resource("r-sse", "Aisha Khan", "Senior Software Engineer", 42),
            _resource("r-jse", "Leo Grant", "Junior Software Engineer", 25),
            _resource("r-app", "Maya Chen", "App Developer", 36),
        ],
        "tasks": [
            _task("t1", "Project initiation and PID", ["r-pm"], 16, [], ["r-pm"], {"r-pm": 16}),
            _task("t2", "Requirements and UX design", ["r-pm"], 32, ["t1"], ["r-pm"], {"r-pm": 32}),
            _task("t3", "Build booking engine and seat database", ["r-sse"], 72, ["t2"], ["r-sse"], {"r-sse": 72}),
            _task("t4", "Build online seat map and checkout UI", ["r-app"], 60, ["t2"], ["r-app", "r-sse", "r-jse"], {"r-app": 60, "r-sse": 60, "r-jse": 84}),
            _task("t5", "Integrate card payment gateway", ["r-sse"], 48, ["t3"], ["r-sse", "r-app"], {"r-sse": 48, "r-app": 48}),
            _task("t6", "Test bookings, refunds and seat limits", ["r-jse"], 70, ["t4", "t5"], ["r-jse", "r-sse", "r-app"], {"r-jse": 70, "r-sse": 50, "r-app": 50}),
            _task("t7", "Staff training and go-live", ["r-pm"], 24, ["t6"], ["r-pm"], {"r-pm": 24}),
            _task("t8", "Go-live and closure", [], 0, ["t7"], [], {}, milestone=True),
        ],
        "cost_items": [
            {"id": "e1", "name": "Cloud hosting setup", "amount": 2400.0, "task_id": "t3"},
            {"id": "e2", "name": "Payment gateway licence", "amount": 1800.0, "task_id": "t5"},
            {"id": "e3", "name": "Design software licences", "amount": 1200.0, "task_id": "t2"},
            {"id": "e4", "name": "Test devices", "amount": 1500.0, "task_id": "t6"},
        ],
        "anchor": {"task_id": "t3", "task_name": "Build booking engine and seat database", "resource_id": "r-sse", "resource_name": "Aisha Khan", "role": "Senior Software Engineer", "next_task_id": "t4", "next_task_name": "Build online seat map and checkout UI", "milestone_task_id": "t8", "equipment_name": "Cloud hosting and payment licences", "points": 9, "point_type": "complex", "hours_per_point": 8},
        "benefits": ["let customers book seats online 24 hours a day", "reduce box-office queues on busy evenings", "prevent double-booking with live seat availability", "capture email addresses for accessibility updates"],
        "requirements": ["show a live seat map for each screening", "hold and reserve seats during checkout", "take card payments securely through a gateway", "issue booking confirmations and refunds", "limit each booking to eight seats"],
        "deliverables": ["Booking engine and seat database", "Online seat map and checkout interface", "Card payment gateway integration", "Tested refunds, seat limits and staff training"],
        "scope_aim": "Launch an online booking platform for Beacon Arts Centre so customers can choose seats and pay securely without queueing.",
        "constraints": [
            {"item": "Budget is £18,000 including licences and labour.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed constraint."},
            {"item": f"Work starts {_long('2025-01-06')} and must finish by {_long('2025-04-11')}.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed deadline."},
            {"item": "Staff work five days a week, eight hours a day.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Basis for the calendar."},
        ],
        "risks": [
            {"risk": "Payment gateway sandbox access is delayed.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "response": "Request sandbox access in week 1 and build a mock gateway fallback for testing."},
            {"risk": "Senior Software Engineer is absent during integration.", "probability": "Medium (3)", "impact": "Medium (2)", "severity": "Medium (6)", "response": "Document integration steps and pair with the app developer."},
            {"risk": "A security patch causes a rollback after go-live.", "probability": "Low (2)", "impact": "High (3)", "severity": "Medium (6)", "response": "Stage patches in a test environment and keep a rollback plan."},
        ],
        "stakeholders": [
            {"stakeholder": "Marcus Bell / Beacon Arts Centre", "responsibility": "Sponsor, budget approval, launch sign-off"},
            {"stakeholder": "Box-office staff", "responsibility": "Use the admin view and support customers"},
            {"stakeholder": "Customers", "responsibility": "Book seats and receive confirmations"},
            {"stakeholder": "Project team", "responsibility": "Design, build, integrate and test the platform"},
        ],
        "quality_gates": ["Requirements sign-off", "UX prototype review", "Code review", "Payment and seat-limit test", "Launch acceptance sign-off"],
        "part_b_issues": {
            "issue_1": {"title": "Payment gateway sandbox delay", "detail": "The payment gateway sandbox was delayed by 5 days.", "keywords": ["gateway", "sandbox", "5 day", "five day", "payment"]},
            "issue_2": {"title": "Senior Software Engineer absence", "detail": "Senior Software Engineer Aisha Khan was absent for 2 days in week 3.", "keywords": ["aisha", "khan", "senior software", "absent", "absence"]},
            "issue_3": {"title": "Security patch rollback after go-live", "detail": "After go-live a security patch forced a 4-day rollback while the payment flow was re-tested.", "keywords": ["security", "patch", "rollback", "4 day", "four day"]},
            "overlap_note": "The delays affect different tasks and may overlap; do not simply add them.",
            "absent_person": "Aisha Khan", "absent_role": "Senior Software Engineer", "senior_person": "Maya Chen",
        },
        "checkpoint_products": [
            {"product": "Booking engine and seat database", "work": "Built and reviewed by Aisha Khan; gateway sandbox arrived 5 days late.", "status": "Complete with delay"},
            {"product": "Seat map and checkout UI", "work": "Built and connected to the booking engine.", "status": "Complete"},
            {"product": "Payment integration and testing", "work": "Integrated after sandbox delay; a security patch caused a 4-day rollback after go-live and was re-tested.", "status": "Corrected"},
        ],
        "checkpoint_lessons": [
            {"lesson": "Request third-party sandbox access before the build starts.", "cause": "Payment gateway sandbox was 5 days late.", "impact": "Integration started late.", "transfer": "Add vendor access to the initiation checklist for future projects."},
            {"lesson": "Pair the app developer with the senior engineer on integration.", "cause": "Aisha Khan was absent for 2 days in week 3.", "impact": "Integration work was shared.", "transfer": "Cross-train on payment integration in the next release."},
            {"lesson": "Stage security patches before applying them to live systems.", "cause": "A security patch forced a rollback.", "impact": "Four days of disrupted bookings after go-live.", "transfer": "Add a staged patch and rollback gate to the release checklist."},
        ],
        "email_benefits_keywords": ["book", "online", "queue", "seat", "24 hours"],
        "booklet_rules": [
            f"Budget: £18,000. Start {_long('2025-01-06')}; deadline {_long('2025-04-11')}.",
            "Working calendar: five days a week, eight hours a day. Weekends add no labour hours.",
            "Senior Software Engineer £42/hour; Junior Software Engineer £25/hour; App Developer £36/hour; Project Manager £40/hour.",
            "Booking engine and seat database: 9 complex function points × 8 hours = 72 hours.",
            "Seat map and checkout UI: 12 general function points; App Developer 5 h/point (60 h), Senior 5 h/point (60 h) or Junior 7 h/point (84 h).",
            "Testing: 10 general function points; Junior 7 h/point (70 h) or Senior/App Developer 5 h/point (50 h).",
            "Part B: payment gateway sandbox delayed 5 days; Aisha Khan (Senior Software Engineer) absent 2 days in week 3; security patch after go-live caused a 4-day rollback.",
        ],
        "bundle": "cinema-platform",
    }


def _spec_hospital() -> dict[str, Any]:
    return {
        "id": "u3-practice-hospital-appointments", "family_id": "u3-hospital-appointments", "family_title": "Hospital appointments system",
        "title": "Unit 3 · Atlas practice — Hospital appointments system", "paper_code": "ATLAS-U3-HOSP",
        "client": "Riverside Health Trust", "sponsor": "Dr Helen Osei", "sponsor_role": "Clinical Services Director",
        "company": "MedLine Digital", "project_name": "Outpatient appointments system — phase 1",
        "start_date": "2025-02-03", "deadline": "2025-05-30", "budget": 25000.0,
        "resources": [
            _resource("r-pm", "You", "Project Manager", 42),
            _resource("r-sse", "Ravi Shah", "Senior Software Engineer", 45),
            _resource("r-jse", "Erin Walsh", "Junior Software Engineer", 26),
            _resource("r-app", "Jonas Weber", "App Developer", 38),
        ],
        "tasks": [
            _task("t1", "Project initiation and PID", ["r-pm"], 24, [], ["r-pm"], {"r-pm": 24}),
            _task("t2", "Clinical requirements and data-protection design", ["r-pm"], 40, ["t1"], ["r-pm"], {"r-pm": 40}),
            _task("t3", "Build appointment scheduling engine", ["r-sse"], 80, ["t2"], ["r-sse"], {"r-sse": 80}),
            _task("t4", "Build patient portal and reminders", ["r-app"], 65, ["t2"], ["r-app", "r-sse", "r-jse"], {"r-app": 65, "r-sse": 65, "r-jse": 91}),
            _task("t5", "Integrate SMS reminder gateway", ["r-sse"], 48, ["t3"], ["r-sse", "r-app"], {"r-sse": 48, "r-app": 48}),
            _task("t6", "Test clinics, cancellations and access control", ["r-jse"], 84, ["t4", "t5"], ["r-jse", "r-sse", "r-app"], {"r-jse": 84, "r-sse": 60, "r-app": 60}),
            _task("t7", "Clinical training and go-live", ["r-pm"], 32, ["t6"], ["r-pm"], {"r-pm": 32}),
            _task("t8", "Go-live and closure", [], 0, ["t7"], [], {}, milestone=True),
        ],
        "cost_items": [
            {"id": "e1", "name": "Secure hosting", "amount": 4800.0, "task_id": "t3"},
            {"id": "e2", "name": "Encryption licences", "amount": 3200.0, "task_id": "t3"},
            {"id": "e3", "name": "SMS gateway setup", "amount": 1500.0, "task_id": "t5"},
            {"id": "e4", "name": "Clinic test devices", "amount": 2000.0, "task_id": "t6"},
        ],
        "anchor": {"task_id": "t3", "task_name": "Build appointment scheduling engine", "resource_id": "r-sse", "resource_name": "Ravi Shah", "role": "Senior Software Engineer", "next_task_id": "t4", "next_task_name": "Build patient portal and reminders", "milestone_task_id": "t8", "equipment_name": "Secure hosting and encryption", "points": 10, "point_type": "complex", "hours_per_point": 8},
        "benefits": ["reduce missed outpatient appointments with timely reminders", "give patients control over booking and cancelling", "protect sensitive patient data to healthcare standards", "free clinical admin time for patient care"],
        "requirements": ["schedule appointments across five outpatient clinics", "allow patients to book, change and cancel appointments", "send SMS reminders 24 hours before each appointment", "enforce role-based access and audit logging", "encrypt patient data at rest and in transit"],
        "deliverables": ["Appointment scheduling engine", "Patient portal and reminder service", "SMS gateway integration", "Access-control and clinical training evidence"],
        "scope_aim": "Deliver a secure outpatient appointments system that reduces missed appointments and gives patients reliable self-service booking.",
        "constraints": [
            {"item": "Budget is £25,000 including hosting, licences and labour.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed constraint."},
            {"item": f"Work starts {_long('2025-02-03')} and must finish by {_long('2025-05-30')}.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed deadline."},
            {"item": "Staff work five days a week, eight hours a day.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Basis for the calendar."},
        ],
        "risks": [
            {"risk": "SMS gateway approval is delayed.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "response": "Submit gateway approval in week 1 and track the sandbox date."},
            {"risk": "Senior Software Engineer is absent during integration.", "probability": "Medium (3)", "impact": "Medium (2)", "severity": "Medium (6)", "response": "Document the integration and cross-train the app developer."},
            {"risk": "A post-go-live defect duplicates appointments.", "probability": "Low (2)", "impact": "High (3)", "severity": "Medium (6)", "response": "Add automated duplicate checks and a hotfix rollback plan."},
        ],
        "stakeholders": [
            {"stakeholder": "Dr Helen Osei / Riverside Health Trust", "responsibility": "Sponsor, clinical safety and budget approval"},
            {"stakeholder": "Clinic receptionists", "responsibility": "Manage schedules and support patients"},
            {"stakeholder": "Patients", "responsibility": "Book, change and attend appointments"},
            {"stakeholder": "Information governance team", "responsibility": "Review data protection and access controls"},
        ],
        "quality_gates": ["Clinical requirements sign-off", "Data-protection review", "Access-control test", "Clinic scheduling and reminder test", "Clinical acceptance sign-off"],
        "part_b_issues": {
            "issue_1": {"title": "SMS gateway approval delay", "detail": "Approval of the SMS gateway sandbox was delayed by 6 days.", "keywords": ["sms", "gateway", "6 day", "six day", "approval"]},
            "issue_2": {"title": "Senior Software Engineer absence", "detail": "Senior Software Engineer Ravi Shah was absent for 3 days in week 4.", "keywords": ["ravi", "shah", "senior software", "absent", "absence"]},
            "issue_3": {"title": "Appointment duplication incident", "detail": "After go-live an appointment duplication bug required a 5-day hotfix and data audit.", "keywords": ["duplicat", "hotfix", "5 day", "five day", "audit"]},
            "overlap_note": "The delays affect different tasks and may overlap; do not simply add them.",
            "absent_person": "Ravi Shah", "absent_role": "Senior Software Engineer", "senior_person": "Jonas Weber",
        },
        "checkpoint_products": [
            {"product": "Scheduling engine", "work": "Built and reviewed by Ravi Shah; SMS approval arrived 6 days late.", "status": "Complete with delay"},
            {"product": "Patient portal", "work": "Built and linked to the scheduling engine.", "status": "Complete"},
            {"product": "SMS reminders and testing", "work": "Integrated after approval delay; a duplication bug after go-live needed a 5-day hotfix and audit.", "status": "Corrected"},
        ],
        "checkpoint_lessons": [
            {"lesson": "Start third-party approvals in initiation.", "cause": "SMS gateway approval took 6 extra days.", "impact": "Reminder integration started late.", "transfer": "Add approval lead times to the next project's risk plan."},
            {"lesson": "Cross-train a second engineer on gateway integration.", "cause": "Ravi Shah was absent for 3 days in week 4.", "impact": "Integration work was reallocated.", "transfer": "Pair engineers on all external integrations."},
            {"lesson": "Add automated duplicate-booking checks before go-live.", "cause": "A defect created duplicate appointments.", "impact": "A 5-day hotfix and audit was required.", "transfer": "Include data-integrity regression tests in future releases."},
        ],
        "email_benefits_keywords": ["missed", "reminder", "patient", "booking", "clinical"],
        "booklet_rules": [
            f"Budget: £25,000. Start {_long('2025-02-03')}; deadline {_long('2025-05-30')}.",
            "Working calendar: five days a week, eight hours a day. Weekends add no labour hours.",
            "Senior Software Engineer £45/hour; Junior Software Engineer £26/hour; App Developer £38/hour; Project Manager £42/hour.",
            "Appointment scheduling engine: 10 complex function points × 8 hours = 80 hours.",
            "Patient portal: 13 general function points; App Developer 5 h/point (65 h), Senior 5 h/point (65 h) or Junior 7 h/point (91 h).",
            "Testing: 12 general function points; Junior 7 h/point (84 h) or Senior/App Developer 5 h/point (60 h).",
            "Part B: SMS gateway approval delayed 6 days; Ravi Shah (Senior Software Engineer) absent 3 days in week 4; appointment duplication bug after go-live required a 5-day hotfix and audit.",
        ],
        "bundle": "hospital-appointments",
    }


def _spec_retail() -> dict[str, Any]:
    return {
        "id": "u3-practice-retail-stock", "family_id": "u3-retail-stock", "family_title": "Retail stock-management rollout",
        "title": "Unit 3 · Atlas practice — Retail stock-management rollout", "paper_code": "ATLAS-U3-STOCK",
        "client": "Harbour Stores Ltd", "sponsor": "Grace Lim", "sponsor_role": "Operations Director",
        "company": "ShelfLogic Systems", "project_name": "Stock management rollout — phase 1",
        "start_date": "2025-03-03", "deadline": "2025-06-27", "budget": 27500.0,
        "resources": [
            _resource("r-pm", "You", "Project Manager", 40),
            _resource("r-sse", "Daniel Fox", "Senior Software Engineer", 44),
            _resource("r-jse", "Priya Shah", "Junior Software Engineer", 25),
            _resource("r-app", "Owen Brooks", "App Developer", 37),
        ],
        "tasks": [
            _task("t1", "Project initiation and PID", ["r-pm"], 16, [], ["r-pm"], {"r-pm": 16}),
            _task("t2", "Store process mapping and requirements", ["r-pm"], 32, ["t1"], ["r-pm"], {"r-pm": 32}),
            _task("t3", "Build stock database and replenishment engine", ["r-sse"], 88, ["t2"], ["r-sse"], {"r-sse": 88}),
            _task("t4", "Build stock-count mobile app", ["r-app"], 70, ["t2"], ["r-app", "r-sse", "r-jse"], {"r-app": 70, "r-sse": 70, "r-jse": 98}),
            _task("t5", "Integrate supplier ordering API", ["r-sse"], 48, ["t3"], ["r-sse", "r-app"], {"r-sse": 48, "r-app": 48}),
            _task("t6", "Test deliveries, returns and low-stock alerts", ["r-jse"], 84, ["t4", "t5"], ["r-jse", "r-sse", "r-app"], {"r-jse": 84, "r-sse": 60, "r-app": 60}),
            _task("t7", "Store staff training and go-live", ["r-pm"], 24, ["t6"], ["r-pm"], {"r-pm": 24}),
            _task("t8", "Go-live and closure", [], 0, ["t7"], [], {}, milestone=True),
        ],
        "cost_items": [
            {"id": "e1", "name": "Barcode scanners (40)", "amount": 4800.0, "task_id": "t3"},
            {"id": "e2", "name": "Label printers (12)", "amount": 3000.0, "task_id": "t3"},
            {"id": "e3", "name": "Secure hosting", "amount": 4500.0, "task_id": "t3"},
            {"id": "e4", "name": "Handheld tablets (10)", "amount": 2500.0, "task_id": "t4"},
        ],
        "anchor": {"task_id": "t3", "task_name": "Build stock database and replenishment engine", "resource_id": "r-sse", "resource_name": "Daniel Fox", "role": "Senior Software Engineer", "next_task_id": "t4", "next_task_name": "Build stock-count mobile app", "milestone_task_id": "t8", "equipment_name": "Barcode scanners, printers and hosting", "points": 11, "point_type": "complex", "hours_per_point": 8},
        "benefits": ["keep shelves stocked with automatic low-stock alerts", "reduce stock write-offs from expired goods", "give managers accurate stock counts every day", "speed up supplier reordering across 12 stores"],
        "requirements": ["maintain a stock database for 12 stores", "generate low-stock replenishment suggestions", "scan deliveries and returns with handheld devices", "send purchase orders through the supplier API", "produce daily stock-count reports"],
        "deliverables": ["Stock database and replenishment engine", "Stock-count mobile app", "Supplier ordering API integration", "Store staff training and rollout evidence"],
        "scope_aim": "Roll out a stock-management system to 12 Harbour Stores branches so staff can count stock accurately and reorder automatically.",
        "constraints": [
            {"item": "Budget is £27,500 including devices, hosting and labour.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed constraint."},
            {"item": f"Work starts {_long('2025-03-03')} and must finish by {_long('2025-06-27')}.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Fixed deadline."},
            {"item": "Staff work five days a week, eight hours a day.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Basis for the calendar."},
        ],
        "risks": [
            {"risk": "Barcode scanner delivery is delayed.", "probability": "Medium (3)", "impact": "High (3)", "severity": "High (9)", "response": "Order scanners early and track delivery milestones."},
            {"risk": "Senior Software Engineer is absent during the API integration.", "probability": "Medium (3)", "impact": "Medium (2)", "severity": "Medium (6)", "response": "Document the API and cross-train the app developer."},
            {"risk": "A supplier API change breaks order synchronisation after go-live.", "probability": "Low (2)", "impact": "High (3)", "severity": "Medium (6)", "response": "Monitor API responses daily and keep a manual order fallback."},
        ],
        "stakeholders": [
            {"stakeholder": "Grace Lim / Harbour Stores Ltd", "responsibility": "Sponsor, budget approval, rollout sign-off"},
            {"stakeholder": "Store managers", "responsibility": "Use stock reports and approve orders"},
            {"stakeholder": "Store staff", "responsibility": "Scan deliveries and complete stock counts"},
            {"stakeholder": "Suppliers", "responsibility": "Receive purchase orders through the API"},
        ],
        "quality_gates": ["Process mapping sign-off", "Database design review", "Scanner acceptance test", "Stock-count and reorder test", "Store rollout acceptance sign-off"],
        "part_b_issues": {
            "issue_1": {"title": "Barcode scanner delivery delay", "detail": "Delivery of the barcode scanners was delayed by 4 days.", "keywords": ["scanner", "barcode", "4 day", "four day", "deliver"]},
            "issue_2": {"title": "Senior Software Engineer absence", "detail": "Senior Software Engineer Daniel Fox was absent for 2 days in week 2.", "keywords": ["daniel", "fox", "senior software", "absent", "absence"]},
            "issue_3": {"title": "Supplier API change incident", "detail": "After go-live a supplier API change caused a 6-day order sync failure requiring manual stock counts.", "keywords": ["supplier", "api", "6 day", "six day", "sync"]},
            "overlap_note": "The delays affect different tasks and may overlap; do not simply add them.",
            "absent_person": "Daniel Fox", "absent_role": "Senior Software Engineer", "senior_person": "Owen Brooks",
        },
        "checkpoint_products": [
            {"product": "Stock database and replenishment engine", "work": "Built and reviewed by Daniel Fox; scanner delivery was 4 days late.", "status": "Complete with delay"},
            {"product": "Stock-count mobile app", "work": "Built and connected to the stock database.", "status": "Complete"},
            {"product": "Supplier ordering API and testing", "work": "Integrated and tested; a supplier API change after go-live caused a 6-day sync failure and manual counts.", "status": "Corrected"},
        ],
        "checkpoint_lessons": [
            {"lesson": "Order scanning devices early and track delivery.", "cause": "Barcode scanners arrived 4 days late.", "impact": "Scanner testing started late.", "transfer": "Add device lead times to the next rollout plan."},
            {"lesson": "Pair the app developer with the senior engineer on API work.", "cause": "Daniel Fox was absent for 2 days in week 2.", "impact": "API tasks were reallocated.", "transfer": "Cross-train on supplier integrations."},
            {"lesson": "Agree API change notices with suppliers.", "cause": "A supplier API change broke order sync.", "impact": "Six days of manual stock counts after go-live.", "transfer": "Add API monitoring and a manual fallback to the support plan."},
        ],
        "email_benefits_keywords": ["shelves", "stock", "reorder", "count", "supplier"],
        "booklet_rules": [
            f"Budget: £27,500. Start {_long('2025-03-03')}; deadline {_long('2025-06-27')}.",
            "Working calendar: five days a week, eight hours a day. Weekends add no labour hours.",
            "Senior Software Engineer £44/hour; Junior Software Engineer £25/hour; App Developer £37/hour; Project Manager £40/hour.",
            "Stock database and replenishment engine: 11 complex function points × 8 hours = 88 hours.",
            "Stock-count mobile app: 14 general function points; App Developer 5 h/point (70 h), Senior 5 h/point (70 h) or Junior 7 h/point (98 h).",
            "Testing: 12 general function points; Junior 7 h/point (84 h) or Senior/App Developer 5 h/point (60 h).",
            "Part B: barcode scanner delivery delayed 4 days; Daniel Fox (Senior Software Engineer) absent 2 days in week 2; supplier API change after go-live caused a 6-day order sync failure.",
        ],
        "bundle": "retail-stock",
    }


SPECS = {
    "u3-practice-school-network": _spec_school,
    "u3-practice-cinema-platform": _spec_cinema,
    "u3-practice-hospital-appointments": _spec_hospital,
    "u3-practice-retail-stock": _spec_retail,
}


# ---------------------------------------------------------------------------
# Generic U3 practice builder
# ---------------------------------------------------------------------------

def _build_project(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": spec["family_id"], "name": spec["project_name"], "start_date": spec["start_date"],
        "deadline": spec["deadline"], "budget": float(spec["budget"]),
        "calendar": {"workdays": [0, 1, 2, 3, 4], "hours_per_day": 8, "holidays": []},
        "resources": [dict(r) for r in spec["resources"]],
        "tasks": [dict(t) for t in spec["tasks"]],
        "cost_items": [dict(c) for c in spec["cost_items"]],
        "meta": {"source": "Atlas-authored Unit 3 practice project", "notes": "Function-point hours, rates, equipment, dates, budget and fault assumptions are scenario facts."},
    }


def _requirements(spec: dict[str, Any], facts: dict[str, Any]) -> list[dict[str, Any]]:
    anchor = spec["anchor"]; server = facts["server_task"]
    budget = float(spec["budget"]); rate = facts["senior_network_rate"]
    return [
        _req("benefits", "Intended benefits of the project", 2, "; ".join(spec["benefits"]),
             "These are intended benefits, not measured outcomes; no benefit is proven by the brief.", [A_PID, A_EMAIL]),
        _req("requirements", "Functional requirements", 2, "; ".join(spec["requirements"]),
             "Each requirement maps to deliverables and work packages.", [A_PID]),
        _req("deliverables", "Required deliverables", 2, "; ".join(spec["deliverables"]),
             "Each deliverable maps to work packages in the schedule.", [A_PID, A_PLAN]),
        _req("roles", "Sponsor, client and project roles", 2, f"Sponsor {spec['sponsor']} ({spec['sponsor_role']}); project manager You ({spec['company']}).",
             f"{spec['sponsor']} is the sponsor; you are the project manager for {spec['company']}.", [A_PID, A_CHECK, A_EMAIL]),
        _req("rates", "Hourly staff rates", 3, "; ".join(f"{r['role']} £{r['rate_per_hour']:g}" for r in spec["resources"]),
             f"{anchor['role']} is £{rate:g}/hour in this project. Multiply hours by rate, never days by rate.", [A_PID, A_PLAN, A_CHECK, A_EMAIL]),
        _req("equipment", "Equipment and licence costs", 3, "; ".join(f"{c['name']} £{c['amount']:,.2f}" for c in spec["cost_items"]),
             "Equipment is separate from labour and each line is counted once.", [A_PID, A_PLAN, A_EMAIL]),
        _req("function-points", "Function-point effort rates", 4, "Complex function points take 8 hours each for senior roles; general function points take 5 hours for senior roles and 7 hours for junior roles.",
             "Apply the correct hours per point for the assigned role.", [A_PLAN]),
        _req("server-effort", "Key delivery task effort", 4, f"{anchor['task_name']}: {anchor['points']} complex function points × {anchor['hours_per_point']} hours = {server['hours']:g} hours.",
             f"{server['hours']:g} hours at 8 hours per day is {server['working_days']} working days for one full-time engineer.", [A_PLAN]),
        _req("calendar", "Five-day, eight-hour working calendar", 4, "Staff work five days a week, eight hours a day.",
             "Weekends are non-working; 8 hours per working day converts hours to days.", [A_PLAN]),
        _req("dates", "Project start and deadline", 2, f"Project starts {_long(spec['start_date'])} and must be completed by {_long(spec['deadline'])}.",
             "Check the forecast finish against the deadline.", [A_PID, A_PLAN, A_EMAIL]),
        _req("faults", "Quality and testing assumptions", 4, "Testing covers normal use, boundary cases and fault repair before go-live.",
             "Include testing, fault repair and regression before the go-live milestone.", [A_PID, A_PLAN]),
        _req("budget", "Allocated budget", 2, f"The project has an allocated budget of £{budget:,.0f}.",
             f"Report forecast and variance honestly against £{budget:,.0f}; the baseline may exceed it.", [A_PID, A_PLAN, A_CHECK, A_EMAIL]),
        _req("business-case", "Business case", 2, "The business case sets out the intended benefits and why the project is needed.",
             "Keep the business case intact and complete the remaining PID sections.", [A_PID]),
        _req("partb-issues", "Part B issues", 5, spec["part_b_issues"]["issue_1"]["detail"] + " " + spec["part_b_issues"]["issue_2"]["detail"] + " " + spec["part_b_issues"]["issue_3"]["detail"],
             "Three distinct events affecting different work; delays may overlap.", [A_CHECK, A_EMAIL]),
        _req("email", "Sponsor email coverage", 6, "Final cost, success criteria, project lifecycle and lessons learned.",
             "Cover all four areas for the sponsor, include successes and issues and do not invent measured benefits.", [A_EMAIL]),
    ]


def _pid_sections(spec: dict[str, Any], facts: dict[str, Any]) -> list[dict[str, Any]]:
    budget = float(spec["budget"])
    return [
        {"id": "project_details", "title": "Project details", "template_hint": "Title, client, sponsor, project manager, dates and budget.", "check": "All fields match the brief.", "worked": {"project_title": spec["project_name"], "project_sponsor": f"{spec['sponsor']}, {spec['sponsor_role']}", "project_client": spec["client"], "project_manager": "You", "company": spec["company"], "start_date": spec["start_date"], "deadline": spec["deadline"], "budget": budget}},
        {"id": "business_case", "title": "Business case", "template_hint": "Keep the intended benefits from the brief.", "check": "All intended benefits preserved.", "worked": {"preserved_items": spec["benefits"]}},
        {"id": "objectives", "title": "SMART objectives", "template_hint": "Measurable objective with a date and relevance.", "check": "Specific, measurable, achievable, relevant and time-bound.", "worked": {"rows": [{"objective": f"Deliver {spec['deliverables'][0].lower()} and {spec['deliverables'][1].lower()} within the £{budget:,.0f} budget by {_long(spec['deadline'])}, with acceptance sign-off.", "measure": "Acceptance sign-off and cost within budget", "date": spec["deadline"], "relevance": "Directly supports the intended benefits in the business case."}]}},
        {"id": "scope", "title": "Scope", "template_hint": "Aims, in-scope and out-of-scope boundaries.", "check": "Scope matches the brief and states boundaries.", "worked": {"aims": spec["scope_aim"], "in_scope": spec["requirements"], "out_of_scope": ["Work beyond phase 1 stores, classrooms or clinics", "Replacement of end-user devices not listed in the brief"], "boundaries": "Phase 1 covers only the deliverables and sites named in the brief."}},
        {"id": "assumptions_constraints", "title": "Assumptions and constraints", "template_hint": "List each assumption and constraint with its source.", "check": "Specific and sourced from the brief.", "worked": {"assumptions": [{"item": "Staff work five days a week, eight hours a day.", "validated_by": "Brief p. 2", "status": "Given", "comments": "Basis for the working calendar."}], "constraints": [{"item": c["item"], "validated_by": c["validated_by"], "status": c["status"], "comments": c["comments"]} for c in spec["constraints"]]}},
        {"id": "risks", "title": "Risk register", "template_hint": "Score probability and impact, then add a contingency.", "check": "Scenario-specific risks with consistent scoring and actionable responses.", "worked": {"rows": spec["risks"]}},
        {"id": "deliverables", "title": "Deliverables", "template_hint": "List each deliverable and its components.", "check": "Deliverables cover the brief.", "worked": {"rows": [{"item": d, "components": "Included in phase 1 scope", "description": "Delivered, tested and accepted before handover."} for d in spec["deliverables"]]}},
        {"id": "stakeholders", "title": "Stakeholders and communication", "template_hint": "Who is affected, who is responsible and how you will communicate.", "check": "Stakeholders, responsibilities and communication plan are complete.", "worked": {"stakeholders": spec["stakeholders"], "communication": [{"method": "Weekly project meeting", "frequency": "Weekly", "purpose": "Progress, risks and decisions"}, {"method": "Email report", "frequency": "Fortnightly", "purpose": "Sponsor update and budget forecast"}]}},
        {"id": "quality", "title": "Quality management", "template_hint": "Quality gates, owners and acceptance evidence.", "check": "Quality gates and acceptance evidence defined.", "worked": {"quality_gates": spec["quality_gates"], "tolerance": "Time and cost tolerance ±10%; escalate any variance to the sponsor."}},
    ]


def _rubric_pid(spec: dict[str, Any]) -> list[dict[str, Any]]:
    budget = f"{int(spec['budget']):,}"
    b1 = spec["benefits"][0].split()[1] if spec["benefits"] else "benefit"
    req_words = "|".join(w for r in spec["requirements"] for w in r.lower().split()[:2] if len(w) > 4)
    return [
        {"id": "business_case", "label": "Keeps the pre-populated business case intact", "pass_min": 1, "partial_min": 0, "source_keys": ["business_case"],
         "groups": [[spec["benefits"][0].split()[0], spec["benefits"][1].split()[0], "benefit", "business case"]], "hint": "Preserve the intended benefits from the brief in the business case."},
        {"id": "objectives", "label": "Includes SMART objectives with measure, date and relevance", "pass_min": 2, "partial_min": 1, "source_keys": ["objectives"],
         "groups": [["objective", "smart"], ["\\d", "budget", "%"], ["2024|2025|deadline|week|month|date"]], "hint": "Add a measurable target, a number or percentage and a date."},
        {"id": "scope", "label": "Scope matches the brief and states boundaries", "pass_min": 2, "partial_min": 1, "source_keys": ["scope", "deliverables"],
         "groups": [[req_words or "deliver"], ["scope|boundar|out of scope|exclude|in scope"]], "hint": "Name the in-scope deliverables and state what is out of scope."},
        {"id": "constraints", "label": "Constraints and assumptions are specific and sourced", "pass_min": 2, "partial_min": 1, "source_keys": ["assumptions_constraints"],
         "groups": [[budget, "budget"], ["8 hour|five days|five-day|8-hour|working day"], ["2024|2025|deadline|start|assumption|constraint"]], "hint": "Use the brief's budget, start, deadline, five-day 8-hour week and assumptions."},
        {"id": "risks", "label": "Risks are scenario-specific, scored consistently and have actionable contingencies", "pass_min": 3, "partial_min": 1, "source_keys": ["risks"],
         "groups": [[spec["risks"][0]["risk"].split()[0].lower(), spec["risks"][1]["risk"].split()[0].lower(), spec["risks"][2]["risk"].split()[0].lower()], ["probability|impact|severity|medium|high|low"], ["contingency|response|mitigat|track|review|rollback|pair|cross-train|order|monitor"]], "hint": "Include specific risks with probability, impact and an actionable response."},
        {"id": "stakeholders", "label": "Stakeholders, communication plan, deliverables and team structure are complete", "pass_min": 3, "partial_min": 1, "source_keys": ["stakeholders", "deliverables"],
         "groups": [[spec["sponsor"].split()[0].lower(), "sponsor", "client"], ["communication|weekly|meeting|report|email"], ["deliverable|handover|training"]], "hint": "Include the sponsor, users, team, communication frequency/type/purpose and deliverables."},
        {"id": "quality", "label": "Quality management and control are addressed", "pass_min": 2, "partial_min": 1, "source_keys": ["quality"],
         "groups": [["test|review|acceptance|gate|sign-off|check"], ["quality|gate|sign-off|tolerance|acceptance"]], "hint": "Add quality gates, owners and acceptance evidence."},
    ]


def _rubric_checkpoint(spec: dict[str, Any]) -> list[dict[str, Any]]:
    issues = spec["part_b_issues"]
    return [
        {"id": "completed_work", "label": "Summarises work completed by the project team", "pass_min": 1, "partial_min": 0, "source_keys": ["products"],
         "groups": [["installed|built|completed|configured|tested|delivered|integrated"]], "hint": "Summarise completed work packages."},
        {"id": "issues", "label": "Issues log includes all three Part B events", "pass_min": 3, "partial_min": 1, "source_keys": ["issues_log"],
         "groups": [issues["issue_1"]["keywords"], issues["issue_2"]["keywords"], issues["issue_3"]["keywords"]], "hint": "Log all three Part B events with their details."},
        {"id": "roles", "label": "Names the absent engineer and their role correctly", "pass_min": 2, "partial_min": 1, "source_keys": ["issues_log"],
         "groups": [[issues["absent_person"].split()[0].lower(), issues["absent_role"].lower()], ["absent|absence|ill|off"]], "hint": f"Name {issues['absent_person']} ({issues['absent_role']}) as the absent engineer."},
        {"id": "overlap", "label": "Recognises delays may overlap and should not simply be added", "pass_min": 1, "partial_min": 0, "source_keys": ["issues_log", "quality"],
         "groups": [["overlap", "not simply add", "cannot add", "dependen", "calendar", "different tasks", "reallocat"]], "hint": "Explain that the delays affect different work and may overlap; do not simply add them."},
        {"id": "quality", "label": "Reports quality/tolerance status and completed testing", "pass_min": 1, "partial_min": 0, "source_keys": ["quality"],
         "groups": [["test", "regression", "tolerance", "quality", "sign-off", "variance"]], "hint": "Add quality activities, testing status and time/cost tolerance."},
        {"id": "lessons", "label": "Lessons are transferable (cause → impact → future practice), not an evaluation", "pass_min": 2, "partial_min": 1, "source_keys": ["lessons"],
         "groups": [["future", "next project", "next rollout", "next release", "cross-train", "early", "transfer", "lesson"], ["cause", "impact", "delay", "prevent", "reallocat", "checklist"]], "hint": "Write cause → impact → what future projects should do differently."},
        {"id": "no_invented", "label": "No invented completion date or completion evidence", "pass_min": 1, "partial_min": 0, "source_keys": ["quality", "products", "issues_log"],
         "groups": [["assumption", "assumed", "estimate", "forecast", "not enough", "no precise", "actual progress", "modelled"]],
         "forbid": [["completed on", "finished on", "new finish date is", "final cost is"]],
         "forbid_detail": "Label modelled dates as assumptions; the checkpoint does not give enough progress data for a precise new finish date.",
         "hint": "Label modelled dates as assumptions and state that there is not enough progress data for a precise finish date."},
    ]


def _rubric_email(spec: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"id": "recipient", "label": "Addressed to the sponsor from the project manager with a clear subject", "pass_min": 2, "partial_min": 1, "source_keys": ["subject", "body", "text"],
         "groups": [[spec["sponsor"].lower(), spec["sponsor"].split()[0].lower()], ["dear|subject|regards|project"]], "hint": f"Address {spec['sponsor']} and include a clear subject/opening."},
        {"id": "cost", "label": "States final cost, budget and justified variance", "pass_min": 2, "partial_min": 1, "source_keys": ["subject", "body", "text"],
         "groups": [["final cost", "forecast", "budget"], ["over", "under", "variance", "£"]], "hint": "State the forecast, the allocated budget and the over/underspend with causes."},
        {"id": "criteria", "label": "Evaluates performance against success criteria with evidence", "pass_min": 2, "partial_min": 1, "source_keys": ["subject", "body", "text"],
         "groups": [spec["email_benefits_keywords"] + ["success criteria", "benefit"], ["evidence", "measured", "reported", "baseline", "not yet", "unmeasured", "requires"]], "hint": "Evaluate each benefit with brief evidence; do not claim unmeasured benefits are proven."},
        {"id": "lifecycle", "label": "Evaluates project management across the lifecycle stages", "pass_min": 3, "partial_min": 1, "source_keys": ["subject", "body", "text"],
         "groups": [["initiation", "planning"], ["execution", "monitoring", "control"], ["closure", "handover", "go-live"]], "hint": "Evaluate initiation, planning, execution, monitoring/control and closure."},
        {"id": "lessons", "label": "Summarises transferable lessons including successes and issues", "pass_min": 2, "partial_min": 1, "source_keys": ["subject", "body", "text"],
         "groups": [["lessons learned", "lesson"], ["future", "next phase", "recommend", "cross-train", "prevent", "track"]], "hint": "Include both successes and issues with transferable actions."},
        {"id": "evidence", "label": "Does not claim unmeasured benefits are proven", "pass_min": 1, "partial_min": 0, "source_keys": ["subject", "body", "text"],
         "groups": [["not yet measured", "no measured", "requires baseline", "not proven", "unmeasured", "not provided", "not yet reported", "requires measurement"]],
         "forbid": [["achieved a verified", "proven saving", "has been proven", "is proven"]],
         "forbid_detail": "The brief does not provide measured benefit data; state that a baseline is required.",
         "hint": "State that benefits are not yet measured and require baseline measurement."},
        {"id": "recommendations", "label": "Gives clear, justified next steps", "pass_min": 1, "partial_min": 0, "source_keys": ["subject", "body", "text"],
         "groups": [["recommend", "next step", "approve", "propose", "we will"]], "hint": "End with clear, justified next steps for the sponsor."},
    ]


def build_practice_lesson(lesson_id: str) -> dict[str, Any] | None:
    fn = SPECS.get(lesson_id)
    if not fn:
        return None
    spec = fn()
    project = _build_project(spec)
    computed = compute_project(project)
    analysis = analyse_budget(project, computed)
    summary = computed["summary"]
    anchor = spec["anchor"]
    tasks = {t["id"]: t for t in computed["tasks"]}
    a_task = tasks[anchor["task_id"]]
    a_rate = float(next(r["rate_per_hour"] for r in computed["resources"] if r["id"] == anchor["resource_id"]))
    # Anchor equipment is the equipment tied to the anchor delivery task (the rest appears later in the schedule).
    equip_total = round(sum(float(c["amount"]) for c in spec["cost_items"] if c.get("task_id") == anchor["task_id"]), 2)
    labour = round(float(a_task["work_hours"]) * a_rate, 2)
    subtotal = round(labour + equip_total, 2)
    budget = float(spec["budget"])
    facts: dict[str, Any] = {
        "unit_id": "unit3", "paper_ref": "31770H", "paper_code": spec["paper_code"], "series": "Atlas practice",
        "total_marks": 66, "part_a_marks": 36, "part_b_marks": 30,
        "client": spec["client"], "sponsor": f"{spec['sponsor']} ({spec['sponsor_role']})", "company": spec["company"],
        "project_manager": "You", "project": spec["project_name"],
        "start_date": spec["start_date"], "deadline": spec["deadline"], "budget": budget,
        "hours_per_day": 8, "days_per_week": 5,
        "team": [{"name": spec["sponsor"], "role": spec["sponsor_role"]}] + [{"name": "You", "role": "Project Manager"}] + [{"name": r["name"], "role": r["role"]} for r in spec["resources"]],
        "rates": {r["role"]: r["rate_per_hour"] for r in spec["resources"]},
        "senior_network_rate": a_rate,
        "server_task": {
            "points": anchor["points"], "point_type": anchor["point_type"], "hours_per_point": anchor["hours_per_point"],
            "hours": float(a_task["work_hours"]), "working_days": int(a_task["duration_days"]), "rate": a_rate,
            "labour": labour, "equipment": equip_total, "subtotal": subtotal, "budget_remaining": round(budget - subtotal, 2),
            "rate_source_note": "Atlas-authored practice rate: all worked answers and costs use this rate.",
        },
        "anchor_task": anchor,
        "requirements": spec["requirements"], "benefits": spec["benefits"], "deliverables": spec["deliverables"],
        "fault_assumptions": {"note": "Testing, fault repair and regression testing are planned before go-live."},
        "part_b_issues": spec["part_b_issues"],
        "assessment_breakdown": [
            {"activity": "Activity 1 · PID", "marks": 22, "advised_minutes": 90, "part": "Part A"},
            {"activity": "Activity 2 · Gantt chart, resource list and cost plan", "marks": 14, "advised_minutes": 60, "part": "Part A", "note": "14 marks jointly across the three outputs; no official sub-split is assumed."},
            {"activity": "Activity 3 · Project checkpoint report", "marks": 8, "advised_minutes": 45, "part": "Part B"},
            {"activity": "Activity 4 · Sponsor email", "marks": 22, "advised_minutes": 75, "part": "Part B"},
        ],
        "evidence_status_note": NO_OFFICIAL_NOTE,
        "rate_override": a_rate, "seed": None,
        "source_kind": "generated",
        "duration": {"parts": [{"part": "Part A", "minutes": 180, "label": "Suggested practice 3 hours", "verified": False}, {"part": "Part B", "minutes": 120, "label": "Suggested practice 2 hours", "verified": False}], "total_guided_hours": 5, "note": "Suggested practice timings for the Atlas-authored booklet; not official."},
        "booklet": {
            "heading": spec["project_name"],
            "brief": f"{spec['client']} ({spec['sponsor']}, {spec['sponsor_role']}) has asked {spec['company']} to deliver {spec['project_name']}. You are the project manager.",
            "rules": spec["booklet_rules"],
            "tables": [
                {"title": "Hourly rates", "rows": [{"role": r["role"], "name": r["name"], "rate": f"£{r['rate_per_hour']:g}/hour"} for r in spec["resources"]]},
                {"title": "Work packages", "rows": [{"id": t["id"], "name": t["name"], "hours": t.get("work_hours", 0), "predecessors": ", ".join(p["id"] for p in t.get("predecessors") or []) or "—"} for t in spec["tasks"]]},
                {"title": "Equipment and licences", "rows": [{"item": c["name"], "amount": f"£{c['amount']:,.2f}"} for c in spec["cost_items"]]},
            ],
            "examples": [
                {"prompt": f"How many hours is {anchor['task_name']}?", "answer": f"{anchor['points']} complex points × {anchor['hours_per_point']} hours = {a_task['work_hours']:g} hours = {a_task['duration_days']} working days at 8 hours/day."},
                {"prompt": "Is the baseline within budget?", "answer": f"No — forecast £{summary['total_cost']:,.2f} against £{budget:,.0f}; over by £{abs(summary['variance']):,.2f}." if summary["over_budget"] else f"Yes — forecast £{summary['total_cost']:,.2f} within £{budget:,.0f}."},
            ],
        },
        "budget_analysis": analysis,
    }
    reqs = _requirements(spec, facts)
    req_map = {r["id"]: r for r in reqs}
    # Steps
    pid_steps = [
        ht.make_step("u3-pid-01", "Keep the business case and write SMART objectives", "Preserve the intended benefits, then write a SMART objective with a measure, date and relevance to the brief.",
                     page=2, quote=req_map["req-u3-benefits"]["quote"], explanation=req_map["req-u3-benefits"]["description"],
                     reqs=["req-u3-benefits", "req-u3-business-case"], frame={"tool_state": {"section": "business_case"}},
                     why="Intended benefits are not measured outcomes; the objective must be measurable and dated.",
                     prediction=("What makes the objective SMART rather than 'finish the project'?", "A specific deliverable, a measure, a date and relevance to the benefits.", "SMART objectives can be checked at closure."),
                     assessment="Activity 1 is worth 22 marks; feedback checks each PID section against the brief."),
        ht.make_step("u3-pid-02", "Transfer constraints, assumptions and risks from the brief", f"Copy the real budget £{budget:,.0f}, start {_long(spec['start_date'])}, deadline {_long(spec['deadline'])}, five-day 8-hour calendar and the scenario risks with scored responses.",
                     page=2, quote=req_map["req-u3-budget"]["quote"], explanation=req_map["req-u3-dates"]["description"],
                     reqs=["req-u3-dates", "req-u3-budget", "req-u3-rates", "req-u3-faults", "req-u3-roles"], frame={"tool_state": {"section": "objectives_constraints_risks"}},
                     pause_for="prediction", prediction=("Which constraint limits how much labour the project can buy?", f"The £{budget:,.0f} budget plus the {_long(spec['deadline'])} deadline.", "Every rate and hour must fit inside the budget and deadline."),
                     assessment="Activity 1 is worth 22 marks; feedback checks each PID section against the brief."),
        ht.make_step("u3-pid-03", "Complete scope, deliverables, stakeholders and quality", "Define what is in and out of scope, list the deliverables, name the sponsor, users and team, and set quality gates with acceptance evidence.",
                     page=2, quote=req_map["req-u3-requirements"]["quote"], explanation=req_map["req-u3-requirements"]["description"],
                     reqs=["req-u3-requirements", "req-u3-deliverables", "req-u3-roles"], frame={"tool_state": {"section": "scope_stakeholders_quality"}},
                     assessment="Activity 1 is worth 22 marks; feedback checks each PID section against the brief."),
    ]
    gantt_steps = ht.u3_planning_steps(facts, project, computed, req_map=req_map)
    check_steps = [
        ht.make_step("u3-check-01", "Log the Part B issues with facts, impact, action and owner", "Record the three Part B events separately from proposed mitigations. Do not invent new completion dates.",
                     page=5, quote=req_map["req-u3-partb-issues"]["quote"], explanation=req_map["req-u3-partb-issues"]["description"],
                     reqs=["req-u3-partb-issues", "req-u3-roles"], frame={"tool_state": {"section": "issues_log"}},
                     why="The delays affect different tasks and may overlap; do not simply add them.",
                     prediction=("Can you add the three delay lengths together to get the total project delay?", "No — they affect different work and may overlap.", "Each delay must be mapped to its affected tasks on the calendar."),
                     assessment="Activity 3 is worth 8 marks; feedback checks the issues log, quality and transferable lessons."),
        ht.make_step("u3-check-02", "Separate completed work, quality and transferable lessons", "Summarise completed work, report testing and tolerance status, and write cause → impact → future-practice lessons rather than an evaluation.",
                     page=5, quote=req_map["req-u3-partb-issues"]["quote"], explanation="Part B asks for completed work, an issues log, quality and lessons learned.",
                     reqs=["req-u3-partb-issues", "req-u3-budget"], frame={"tool_state": {"section": "completed_work_quality_lessons"}},
                     assessment="Activity 3 is worth 8 marks; feedback checks the issues log, quality and transferable lessons."),
    ]
    email_steps = [
        ht.make_step("u3-email-01", "Lead with the decision and report the forecast honestly", f"Write to {spec['sponsor']} as sponsor using a clear subject. State the forecast £{summary['total_cost']:,.2f}, the £{budget:,.0f} budget and the variance with its causes.",
                     page=6, quote=req_map["req-u3-budget"]["quote"], explanation=req_map["req-u3-budget"]["description"],
                     reqs=["req-u3-budget", "req-u3-rates", "req-u3-equipment"], frame={"tool_state": {"section": "final_cost"}},
                     prediction=("Is the project over or under budget?", f"{'Over' if summary['over_budget'] else 'Under'} by £{abs(summary['variance']):,.2f}.", "Variance = budget − forecast."),
                     assessment="Activity 4 is worth 22 marks; feedback checks audience, evidence, lifecycle evaluation and lessons."),
        ht.make_step("u3-email-02", "Evaluate success criteria and the lifecycle with evidence", "Assess each benefit against paper-supported evidence, state clearly what is not yet measured, and evaluate the project across initiation, planning, execution, monitoring/control and closure.",
                     page=6, quote=req_map["req-u3-email"]["quote"], explanation=req_map["req-u3-email"]["description"],
                     reqs=["req-u3-benefits", "req-u3-partb-issues", "req-u3-dates"], frame={"tool_state": {"section": "success_criteria_lifecycle"}},
                     pause_for="prediction", prediction=("Has the project proved every intended benefit?", "No — the brief gives no measured benefit data, so a baseline is required.", "Do not claim unmeasured savings are proven."),
                     assessment="Activity 4 is worth 22 marks; feedback checks audience, evidence, lifecycle evaluation and lessons."),
        ht.make_step("u3-email-03", "Transfer lessons and recommend next steps", "Summarise transferable lessons from successes and issues, then recommend clear next steps for the sponsor.",
                     page=6, quote=req_map["req-u3-email"]["quote"], explanation="Cover lessons learned and recommendations for the next phase.",
                     reqs=["req-u3-partb-issues", "req-u3-benefits"], frame={"tool_state": {"section": "lessons_recommendations"}},
                     assessment="Activity 4 is worth 22 marks; feedback checks audience, evidence, lifecycle evaluation and lessons."),
    ]
    # Worked checkpoint & email
    issues = spec["part_b_issues"]
    products = spec["checkpoint_products"]
    lessons = spec["checkpoint_lessons"]
    worked_quality = {
        "time": f"Variance recorded against the {_long(spec['deadline'])} deadline; baseline preserved.",
        "cost": f"Forecast £{summary['total_cost']:,.2f} against the £{budget:,.0f} budget; variance £{summary['variance']:,.2f}.",
        "quality": "Testing and quality gates completed; regression checks rerun after each fix. " + issues["overlap_note"] + " Part B does not give enough actual progress data to invent a precise new finish date, so affected work is stated as an assumption.",
    }
    worked_issues = [{"date": "Part B", "raised_by": "Project Manager", "description": issues[k]["detail"], "action": "Logged and assessed against affected tasks", "status": "Open"} for k in ("issue_1", "issue_2", "issue_3")]
    worked_email = (
        f"Dear {spec['sponsor']},\n\nSubject: {spec['project_name']} — final cost, benefits and lessons\n\n"
        f"The final cost forecast for {spec['project_name']} is £{summary['total_cost']:,.2f} against the allocated budget of £{budget:,.0f}, a variance of £{summary['variance']:,.2f}. "
        f"{'The project is over budget because the required labour hours and equipment costs exceed the allocation.' if summary['over_budget'] else 'The project is within budget.'} "
        f"The forecast finish date is {summary['finish_date']} against the {_long(spec['deadline'])} deadline ({summary['late_working_days']} working days late).\n\n"
        f"Success criteria: the brief lists these intended benefits: {'; '.join(spec['benefits'])}. The delivered scope supports them, but the brief does not provide measured benefit data, so these benefits are not yet measured and require baseline measurement before any saving is claimed.\n\n"
        f"Project lifecycle: initiation and planning established the PID, requirements, risks and schedule. Execution delivered the work packages, while monitoring and control tracked cost, time and quality through the issues log. Closure included training, handover and go-live review. "
        f"The Part B issues were: {issues['issue_1']['detail']} {issues['issue_2']['detail']} {issues['issue_3']['detail']} These delays affect different tasks and may overlap.\n\n"
        f"Lessons learned for future projects: {' '.join(l['lesson'] for l in lessons)} "
        f"Recommendation: approve the closure report and apply these controls to the next phase, starting with early third-party tracking and cross-training."
    )
    pid_worked = {"sections": _pid_sections(spec, facts), "text": f"{spec['project_name']} PID for {spec['client']}.", "template_file": "", "business_case_preserved": True}
    pid_worked["text"] = " ".join(ht._depth("", "", "", "") for _ in [0]) if False else pid_worked["text"]
    common = {"family_id": spec["family_id"], "family_title": spec["family_title"], "mark_bands": [], "examiner_evidence": [], "assessment_note": NO_OFFICIAL_NOTE}
    activities = [
        {
            "id": A_PID, "number": 1, "part": "Part A", "title": "Activity 1 · PID", "short_title": "PID", "marks": 22, "advised_minutes": 90, "tool": "pid",
            "submission": "project_initiation_document_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": f"Complete a project initiation document for {spec['project_name']}: project details, business case, SMART objectives, scope, assumptions and constraints, risks, deliverables, stakeholders, communication and quality.",
            "brief": "Keep the business case intact and complete every PID section with specific, sourced facts.",
            "steps": pid_steps, **common,
            "worked": pid_worked,
            "checks": [
                {"id": "business_case", "label": "Keeps the pre-populated business case intact", "type": "pid"},
                {"id": "objectives", "label": "Includes SMART objectives with measure, date and relevance", "type": "pid"},
                {"id": "scope", "label": "Scope matches the brief and states boundaries", "type": "pid"},
                {"id": "constraints", "label": "Constraints and assumptions are specific and sourced", "type": "pid"},
                {"id": "risks", "label": "Risks are scenario-specific, scored consistently and have actionable contingencies", "type": "pid"},
                {"id": "stakeholders", "label": "Stakeholders, communication plan, deliverables and team structure are complete", "type": "pid"},
                {"id": "quality", "label": "Quality management and control are addressed", "type": "pid"},
            ],
            "grading": {"kind": "writing", "parts": _rubric_pid(spec), "comparison": "Compare each PID section with the worked example. Every claim must trace to a fact in the brief."},
            "common_mistakes": [
                {"mistake": "Generic risks with no response", "why": "A risk without probability, impact and contingency cannot be managed.", "fix": "Score each risk and add a specific response."},
                {"mistake": "Objectives with no measure or date", "why": "They cannot be verified at closure.", "fix": "Add a measurable target and a date."},
            ],
            "transfer": {"prompt": "Change the deadline by two weeks and state which PID sections and schedule dates change.", "answer": "Update the deadline in project details, objectives and constraints, then recalculate the schedule and late working days."},
        },
        {
            "id": A_PLAN, "number": 2, "part": "Part A", "title": "Activity 2 · Gantt, resources & costs", "short_title": "Gantt, resources & costs", "marks": 14, "advised_minutes": 60, "tool": "gantt",
            "submission": "Gantt chart PDF, resource list PDF and cost plan PDF",
            "requirement": f"Produce a Gantt chart, resource list and cost plan for {spec['project_name']} using the brief's calendar, rates, effort, dependencies and budget.",
            "brief": "Build the schedule from the brief, assign named resources at their rates, separate equipment from labour and report the forecast honestly.",
            "steps": gantt_steps, **common,
            "worked": {
                "project": project, "computed": computed, "budget_analysis": analysis,
                "task_by_id": {t["id"]: t for t in computed["tasks"]},
                "cost_rows": [{"task": t["name"], "resource": a.get("resource_id"), "hours": a.get("hours"), "rate": a.get("rate_per_hour"), "cost": a.get("cost")} for t in computed["tasks"] for a in t.get("assignments") or []],
                "equipment_rows": computed.get("cost_items") or [],
                "cost_summary": summary,
                "reconciliation": f"Labour £{summary['labour_cost']:,.2f} + equipment £{summary['equipment_cost']:,.2f} = £{summary['total_cost']:,.2f} against £{budget:,.0f} budget; finish {summary['finish_date']} vs {spec['deadline']} deadline.",
                "pdf_outputs": ["gantt", "resources", "cost"],
            },
            "checks": [
                {"id": "server_task", "label": f"{anchor['task_name']}: {facts['server_task']['hours']:g} hours, {facts['server_task']['working_days']} working days, assigned to {anchor['role']} at £{a_rate:g}/hour", "type": "gantt"},
                {"id": "costs", "label": "Labour uses hours × rate; equipment counted once separately", "type": "gantt"},
                {"id": "calendar", "label": "Uses Mon–Fri 8-hour working calendar and excludes weekends from labour", "type": "gantt"},
                {"id": "dependencies", "label": "Has genuine dependencies including testing/regression before go-live", "type": "gantt"},
                {"id": "resources", "label": "Every work package has a named resource; resource list reconciles with assignments", "type": "gantt"},
                {"id": "budget_deadline", "label": "Shows budget variance and deadline status honestly", "type": "gantt"},
                {"id": "three_outputs", "label": "Exports separate Gantt, resource list and cost plan PDFs", "type": "gantt"},
            ],
            "grading": {"kind": "gantt"},
            "common_mistakes": [
                {"mistake": "Multiplying days by the hourly rate", "why": "Rates are per hour, not per day.", "fix": "Multiply work hours by the hourly rate."},
                {"mistake": "Hiding the budget overrun", "why": "The sponsor needs an honest forecast and variance.", "fix": "Report forecast, budget, variance and the proposed changes for review."},
            ],
            "transfer": {"prompt": "Change the key engineer's hourly rate and state what changes in the forecast and what stays the same.", "answer": "Labour cost and forecast change; task durations and dates stay the same because duration depends on hours, not rate."},
        },
        {
            "id": A_CHECK, "number": 3, "part": "Part B", "title": "Activity 3 · Checkpoint report", "short_title": "Checkpoint report", "marks": 8, "advised_minutes": 45, "tool": "checkpoint",
            "submission": "project_checkpoint_report_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": "Complete the project checkpoint report: summary of work completed, issues log, quality/tolerance status and transferable lessons.",
            "brief": "Record the Part B events with facts, impact, action and owner. Keep lessons transferable and do not invent dates.",
            "steps": check_steps, **common,
            "worked": {"template_file": "", "products": products, "issues_log": worked_issues, "quality": worked_quality, "lessons": lessons,
                       "recalculated_note": "Part B does not provide enough actual progress data to invent a precise new completion date. State the affected work, assumptions and mitigation."},
            "checks": [
                {"id": "completed_work", "label": "Summarises work completed by the project team", "type": "checkpoint"},
                {"id": "issues", "label": "Issues log includes all three Part B events", "type": "checkpoint"},
                {"id": "roles", "label": "Names the absent engineer and their role correctly", "type": "checkpoint"},
                {"id": "overlap", "label": "Recognises delays may overlap and should not simply be added", "type": "checkpoint"},
                {"id": "quality", "label": "Reports quality/tolerance status and completed testing", "type": "checkpoint"},
                {"id": "lessons", "label": "Lessons are transferable (cause → impact → future practice), not an evaluation", "type": "checkpoint"},
                {"id": "no_invented", "label": "No invented completion date or completion evidence", "type": "checkpoint"},
            ],
            "grading": {"kind": "writing", "parts": _rubric_checkpoint(spec), "comparison": "Compare with the worked checkpoint report: facts, impact, action and owner for each issue; lessons are cause → impact → future practice."},
            "common_mistakes": [
                {"mistake": "Adding the delays together", "why": "They affect different tasks and may overlap.", "fix": "Map each delay to its affected tasks and dependencies."},
                {"mistake": "Inventing a new completion date", "why": "Part B does not give enough actual progress data.", "fix": "State assumptions and what must be recalculated."},
            ],
            "transfer": {"prompt": "Write one transferable lesson from the Part B events using cause → impact → future practice.", "answer": "Cause, impact and the specific change a future project should make."},
        },
        {
            "id": A_EMAIL, "number": 4, "part": "Part B", "title": "Activity 4 · Sponsor email", "short_title": "Sponsor email", "marks": 22, "advised_minutes": 75, "tool": "email",
            "submission": "email_[Registration number]_[surname]_[first letter of first name] as PDF",
            "requirement": f"Write an email to {spec['sponsor']} ({spec['sponsor_role']}) evaluating the final cost, success criteria, project lifecycle and lessons learned, with recommendations.",
            "brief": "Address the sponsor directly, report the forecast honestly, evaluate evidence and do not claim unmeasured benefits are proven.",
            "steps": email_steps, **common,
            "worked": {"text": worked_email, "template_file": "", "subject": f"{spec['project_name']} — completion, final cost and lessons for the next phase",
                       "from": f"You, Project Manager, {spec['company']}", "to": f"{spec['sponsor']}, {spec['sponsor_role']}",
                       "success_criteria_table": [{"criterion": b, "evidence": "Delivered scope supports this benefit; no measured data is provided in the brief, so baseline measurement is required."} for b in spec["benefits"]]},
            "checks": [
                {"id": "recipient", "label": "Addressed to the sponsor from the project manager with a clear subject", "type": "email"},
                {"id": "cost", "label": "States final cost, budget and justified variance", "type": "email"},
                {"id": "criteria", "label": "Evaluates performance against success criteria with evidence", "type": "email"},
                {"id": "lifecycle", "label": "Evaluates project management across the lifecycle stages", "type": "email"},
                {"id": "lessons", "label": "Summarises transferable lessons including successes and issues", "type": "email"},
                {"id": "evidence", "label": "Does not claim unmeasured benefits are proven", "type": "email"},
                {"id": "recommendations", "label": "Gives clear, justified next steps", "type": "email"},
            ],
            "grading": {"kind": "writing", "parts": _rubric_email(spec), "comparison": "Compare with the worked sponsor email: direct audience, honest forecast, evidence-limited benefit judgements, lifecycle evaluation, lessons and recommendations."},
            "common_mistakes": [
                {"mistake": "Claiming benefits are proven", "why": "The brief gives no measured benefit data.", "fix": "State that benefits require baseline measurement."},
                {"mistake": "Only reporting cost", "why": "The brief asks for success criteria, lifecycle and lessons too.", "fix": "Cover all four areas in clearly structured paragraphs."},
            ],
            "transfer": {"prompt": "Write one paragraph evaluating a lifecycle stage with evidence from the project.", "answer": "Name the stage, cite a specific event or control and judge how well it was managed with an improvement."},
        },
    ]
    lesson = {
        "id": spec["id"], "unit_id": "unit3", "source_kind": "generated", "lesson_version": LESSON_VERSION,
        "pack_version": PACK_VERSION, "family_id": spec["family_id"], "family_title": spec["family_title"],
        "title": spec["title"], "subtitle": f"BTEC L3 Computing · Unit 3 Planning and Management of Computing Projects · 31770H · Atlas-authored practice booklet · not a Pearson paper",
        "paper_ref": "31770H", "paper_code": spec["paper_code"], "series": "Atlas practice", "file_id": "",
        "file_name": f"Atlas practice booklet — {spec['family_title']}",
        "source_docs": [{"role": "practice_booklet", "file_id": "", "name": f"Atlas practice booklet — {spec['family_title']}", "pages": 7, "status": "generated", "note": "Atlas-authored practice booklet. Not a Pearson paper."}],
        "source_status": {"question_paper": "generated", "mark_scheme": "none", "examiner_report": "none",
                          "note": "Atlas-authored practice project: no official examiner judgement, matched mark scheme or grade guarantee applies."},
        "total_marks": 66, "duration": facts["duration"], "variant_seed": None,
        "variation_notes": [f"Atlas-authored Unit 3 practice project: {spec['family_title']}.", "Rates, effort, dependencies, equipment and budget are scenario facts defined in the booklet.", "No Pearson attribution, examiner judgement or grade guarantee applies."],
        "facts": facts, "requirements": reqs, "annotations": [], "activities": activities, "examiner_examples": [],
        "official_document_notes": {"mark_scheme_file": "", "examiner_report_file": "", "note": NO_OFFICIAL_NOTE},
        "planning_note_correction": f"Atlas-authored practice project: {anchor['task_name']} takes {anchor['points']} complex points × {anchor['hours_per_point']} hours = {a_task['work_hours']:g} hours = {a_task['duration_days']} working days at £{a_rate:g}/hour. Baseline forecast £{summary['total_cost']:,.2f} against £{budget:,.0f}; {'over budget by £' + format(abs(summary['variance']), ',.2f') if summary['over_budget'] else 'within budget'}.",
        "practice_family": True, "booklet": facts["booklet"],
    }
    return lesson
