"""Industry-specific reporting packs with realistic synthetic datasets and KPI templates.

Supports Financial, Retail, Healthcare, Education, HR, Marketing, and Operations reporting.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any, Dict, List

INDUSTRY_PACKS: Dict[str, Dict[str, Any]] = {
    "financial": {
        "name": "Financial Reporting",
        "description": "Revenue, expenses, P&L variance, cash flow, and budget performance reporting.",
        "reports": ["Revenue & P&L Statement", "Budget Variance Analysis", "Cash Flow Summary", "Expense Breakdown by Department"],
        "dataset_name": "FY2026 Financial Ledger",
        "category": "financial",
    },
    "retail": {
        "name": "Retail & Commerce",
        "description": "Daily sales, product performance, inventory turnover, branch & supplier analytics.",
        "reports": ["Daily Sales Snapshot", "Product & SKU Performance", "Inventory Stock Movement", "Branch Comparison Report"],
        "dataset_name": "Retail Store Sales 2026",
        "category": "retail",
    },
    "healthcare": {
        "name": "Healthcare Operations",
        "description": "Synthetic patient throughput, appointment load, department utilization, and SLA metrics (privacy-safe).",
        "reports": ["Department Utilization Report", "Appointment Throughput", "Resource Allocation Summary", "Average Wait Time Trend"],
        "dataset_name": "Hospital Operations (Synthetic)",
        "category": "healthcare",
    },
    "education": {
        "name": "Education Analytics",
        "description": "Student performance, attendance, examination results, faculty and department progress.",
        "reports": ["Student Academic Progress", "Attendance Compliance Report", "Department Exam Results", "Faculty Workload Summary"],
        "dataset_name": "Academic Term Performance",
        "category": "education",
    },
    "hr": {
        "name": "Human Resources",
        "description": "Workforce performance, attendance, leave statistics, attrition, and recruitment analytics.",
        "reports": ["Workforce Overview", "Attendance & Leave Summary", "Recruitment Funnel Report", "Department Performance Matrix"],
        "dataset_name": "HR Workforce Analytics",
        "category": "hr",
    },
    "marketing": {
        "name": "Marketing Performance",
        "description": "Campaign ROI, conversion rates, lead generation, customer engagement, and channel comparison.",
        "reports": ["Campaign ROI Analysis", "Channel Conversion Funnel", "Lead Generation Trend", "Customer Engagement Summary"],
        "dataset_name": "Marketing Campaigns 2026",
        "category": "marketing",
    },
    "operations": {
        "name": "Operations & SLA",
        "description": "Operational efficiency, productivity, resource utilization, bottleneck & SLA reporting.",
        "reports": ["SLA Compliance Dashboard", "Process Bottleneck Report", "Resource Utilization Summary", "Throughput Efficiency Trend"],
        "dataset_name": "Operations Throughput Log",
        "category": "operations",
    },
    "banking": {
        "name": "Banking & Lending",
        "description": "Loan portfolio quality, NPL ratios, net interest income, deposits, and branch liquidity.",
        "reports": ["Loan Portfolio Health", "Net Interest Margin Report", "Branch Deposits Summary", "Credit Risk Exposure"],
        "dataset_name": "Banking Portfolio (Synthetic)",
        "category": "banking",
    },
    "insurance": {
        "name": "Insurance & Claims",
        "description": "Written premiums, claims loss ratios, underwriting margin, and policy renewal rates.",
        "reports": ["Claims Loss Ratio Report", "Policy Renewal Cohort", "Underwriting Margin", "Agent Production Summary"],
        "dataset_name": "Insurance Claims Ledger",
        "category": "insurance",
    },
    "logistics": {
        "name": "Logistics & Supply Chain",
        "description": "On-time delivery, freight cost per mile, carrier performance, and warehouse dwell time.",
        "reports": ["Carrier On-Time Report", "Freight Cost Analysis", "Route Efficiency Summary", "Dwell Time Exceptions"],
        "dataset_name": "Logistics Shipments 2026",
        "category": "logistics",
    },
    "manufacturing": {
        "name": "Manufacturing & OEE",
        "description": "Overall equipment effectiveness, yield rate, scrap cost, downtime, and production output.",
        "reports": ["Plant OEE Scorecard", "Scrap & Defect Trend", "Line Downtime Analysis", "Production Output Summary"],
        "dataset_name": "Manufacturing Production Log",
        "category": "manufacturing",
    },
    "telecom": {
        "name": "Telecommunications",
        "description": "ARPU, subscriber churn, network uptime, bandwidth utilization, and ticket resolution.",
        "reports": ["Subscriber Churn & ARPU", "Regional Network Uptime", "Bandwidth Capacity Report", "Support SLA Trend"],
        "dataset_name": "Telecom Operations 2026",
        "category": "telecom",
    },
    "real_estate": {
        "name": "Real Estate & Leasing",
        "description": "Occupancy rates, NOI, rent collection, lease renewals, and maintenance cost per sqft.",
        "reports": ["Portfolio Occupancy & NOI", "Rent Collection Summary", "Lease Expiration Schedule", "Maintenance Expense Report"],
        "dataset_name": "Property Portfolio Analytics",
        "category": "real_estate",
    },
    "hospitality": {
        "name": "Hospitality & Hotels",
        "description": "RevPAR, ADR, occupancy percentage, booking channel mix, and guest satisfaction scores.",
        "reports": ["RevPAR & ADR Executive Report", "Occupancy by Property", "Channel Mix Analysis", "Guest Satisfaction Trend"],
        "dataset_name": "Hotel Performance 2026",
        "category": "hospitality",
    },
    "ecommerce": {
        "name": "E-Commerce Analytics",
        "description": "GMV, average order value, cart abandonment, conversion rate, refund rate, and CAC.",
        "reports": ["GMV & AOV Performance", "Conversion Funnel Report", "Refund & Return Analysis", "Customer Acquisition Summary"],
        "dataset_name": "E-Commerce Orders 2026",
        "category": "ecommerce",
    },
    "government": {
        "name": "Government Administration",
        "description": "Public budget execution, citizen service SLAs, permit turnaround, and program outcomes.",
        "reports": ["Public Budget Execution", "Permit Processing SLA", "Department Service Metrics", "Grant Utilization Summary"],
        "dataset_name": "Civic Services Performance",
        "category": "government",
    },
    "nonprofit": {
        "name": "Non-Profit & Grants",
        "description": "Donor retention, fundraising efficiency, grant spend compliance, and beneficiary reach.",
        "reports": ["Donor Retention & Giving", "Grant Spend Compliance", "Program Impact Report", "Fundraising Cost Ratio"],
        "dataset_name": "Non-Profit Impact Ledger",
        "category": "nonprofit",
    },
}


def generate_synthetic_dataset(industry: str, seed: int = 42) -> List[Dict[str, Any]]:
    rng = random.Random(seed)
    start = date(2026, 1, 1)
    rows: List[Dict[str, Any]] = []

    if industry == "financial":
        depts = ["Enterprise Sales", "Cloud Platform", "Consulting", "Operations", "R&D", "Marketing"]
        for m in range(12):
            dt = (start + timedelta(days=30 * m)).isoformat()
            for dept in depts:
                budget = rng.randint(120000, 480000)
                revenue = int(budget * rng.uniform(0.95, 1.48))
                expense = int(budget * rng.uniform(0.75, 1.12))
                if m == 9 and dept == "Cloud Platform":
                    revenue = int(revenue * 1.95)  # intentional anomaly for AI demo
                rows.append({
                    "period": dt,
                    "department": dept,
                    "revenue": revenue,
                    "expense": expense,
                    "profit": revenue - expense,
                    "budget": budget,
                    "variance": revenue - budget,
                })
    elif industry == "retail":
        branches = ["North Flagship", "Downtown Hub", "Westside Mall", "East Outlet", "Online Store"]
        cats = ["Electronics", "Apparel", "Home & Living", "Accessories"]
        for d in range(18):
            dt = (start + timedelta(days=d * 10)).isoformat()
            for br in branches:
                cat = rng.choice(cats)
                units = rng.randint(40, 320)
                price = rng.uniform(22.0, 240.0)
                sales = round(units * price, 2)
                rows.append({
                    "date": dt,
                    "branch": br,
                    "category": cat,
                    "units_sold": units,
                    "sales_amount": sales,
                    "inventory_remaining": rng.randint(15, 280),
                    "returns": rng.randint(0, 14),
                })
    elif industry == "healthcare":
        depts = ["Cardiology", "Emergency", "Pediatrics", "Orthopedics", "Radiology", "Oncology"]
        for m in range(8):
            dt = (start + timedelta(days=30 * m)).isoformat()
            for dept in depts:
                appts = rng.randint(180, 620)
                rows.append({
                    "month": dt,
                    "department": dept,
                    "appointments": appts,
                    "patients_served": int(appts * rng.uniform(0.84, 0.98)),
                    "avg_wait_minutes": round(rng.uniform(11.0, 48.0), 1),
                    "bed_utilization_pct": round(rng.uniform(58.0, 94.0), 1),
                    "satisfaction_score": round(rng.uniform(3.7, 4.9), 2),
                })
    elif industry == "education":
        depts = ["Computer Science", "Mathematics", "Economics", "Biology", "Business Admin"]
        for term in range(1, 5):
            for dept in depts:
                students = rng.randint(90, 260)
                rows.append({
                    "term": f"2026-Q{term}",
                    "department": dept,
                    "enrolled_students": students,
                    "avg_exam_score": round(rng.uniform(66.0, 89.5), 1),
                    "attendance_pct": round(rng.uniform(79.0, 96.5), 1),
                    "pass_rate_pct": round(rng.uniform(82.0, 98.5), 1),
                    "faculty_ratio": round(students / rng.randint(6, 14), 1),
                })
    elif industry == "hr":
        depts = ["Engineering", "Sales", "Customer Success", "Finance", "People Ops", "Product"]
        for q in range(1, 5):
            for dept in depts:
                headcount = rng.randint(18, 95)
                rows.append({
                    "quarter": f"2026-Q{q}",
                    "department": dept,
                    "headcount": headcount,
                    "attendance_pct": round(rng.uniform(91.0, 98.5), 1),
                    "leave_days_avg": round(rng.uniform(2.5, 6.8), 1),
                    "open_roles": rng.randint(0, 9),
                    "attrition_pct": round(rng.uniform(1.2, 7.5), 2),
                    "performance_index": round(rng.uniform(74.0, 93.0), 1),
                })
    elif industry == "marketing":
        channels = ["Organic Search", "Paid Social", "Email Campaigns", "Webinars", "Partner Referrals"]
        for m in range(8):
            dt = (start + timedelta(days=30 * m)).isoformat()
            for ch in channels:
                spend = rng.randint(4000, 32000)
                leads = int(spend / rng.uniform(24.0, 72.0))
                conversions = int(leads * rng.uniform(0.06, 0.21))
                revenue = round(conversions * rng.uniform(420.0, 1280.0), 2)
                rows.append({
                    "month": dt,
                    "channel": ch,
                    "ad_spend": spend,
                    "leads": leads,
                    "conversions": conversions,
                    "attributed_revenue": revenue,
                    "roi_pct": round(((revenue - spend) / spend) * 100.0, 1),
                })
    elif industry == "operations":
        units = ["Logistics Hub A", "Support Tier 1", "Support Tier 2", "Fulfillment Center", "IT Ops"]
        for w in range(10):
            dt = (start + timedelta(days=w * 7)).isoformat()
            for u in units:
                tickets = rng.randint(80, 420)
                rows.append({
                    "week": dt,
                    "unit": u,
                    "work_items": tickets,
                    "completed_on_time": int(tickets * rng.uniform(0.81, 0.99)),
                    "sla_compliance_pct": round(rng.uniform(83.0, 99.4), 1),
                    "avg_cycle_hours": round(rng.uniform(2.1, 18.4), 1),
                    "utilization_pct": round(rng.uniform(62.0, 95.0), 1),
                })
    else:
        # Tailored synthetic datasets for v2.0 vertical packs
        spec_map = {
            "banking": (["Retail Lending", "Commercial", "Mortgage", "Treasury"], ("loan_volume", 150000, 980000), ("net_interest_income", 12000, 65000), ("npl_ratio_pct", 0.4, 3.8)),
            "insurance": (["Auto", "Health", "Property", "Commercial Liability"], ("written_premium", 80000, 420000), ("claims_paid", 40000, 290000), ("loss_ratio_pct", 45.0, 88.0)),
            "logistics": (["Express Air", "Regional Ground", "Ocean Freight", "Last Mile"], ("shipments", 200, 1400), ("freight_cost", 18000, 92000), ("on_time_pct", 82.0, 99.1)),
            "manufacturing": (["Plant North", "Plant South", "Assembly B", "Packaging C"], ("units_produced", 1200, 8500), ("scrap_cost", 1500, 14000), ("oee_pct", 64.0, 93.5)),
            "telecom": (["Northeast", "Midwest", "West Coast", "Southeast"], ("subscribers", 15000, 95000), ("arpu", 42.0, 88.0), ("churn_pct", 0.8, 3.4)),
            "real_estate": (["Metro Tower", "Tech Park", "Harbor Plaza", "Retail Strip"], ("rental_income", 60000, 280000), ("maintenance_cost", 8000, 42000), ("occupancy_pct", 76.0, 98.5)),
            "hospitality": (["Grand Downtown", "Airport Inn", "Resort Bay", "City Boutique"], ("room_revenue", 35000, 190000), ("adr", 115.0, 340.0), ("occupancy_pct", 58.0, 94.0)),
            "ecommerce": (["Direct Web", "Mobile App", "Marketplace A", "Social Shop"], ("gmv", 45000, 260000), ("orders", 420, 2900), ("conversion_pct", 1.8, 6.4)),
            "government": (["Public Works", "Licensing", "Parks & Rec", "Housing"], ("allocated_budget", 90000, 450000), ("spent_amount", 65000, 410000), ("sla_met_pct", 79.0, 97.5)),
            "nonprofit": (["Clean Water", "STEM Youth", "Food Bank", "Disaster Relief"], ("donations", 25000, 185000), ("program_spend", 20000, 160000), ("retention_pct", 54.0, 89.0)),
        }
        segments, m1, m2, m3 = spec_map.get(industry, spec_map["banking"])
        for m in range(8):
            dt = (start + timedelta(days=30 * m)).isoformat()
            for seg in segments:
                rows.append({
                    "period": dt,
                    "segment": seg,
                    m1[0]: round(rng.uniform(m1[1], m1[2]), 2),
                    m2[0]: round(rng.uniform(m2[1], m2[2]), 2),
                    m3[0]: round(rng.uniform(m3[1], m3[2]), 2),
                })
    return rows
