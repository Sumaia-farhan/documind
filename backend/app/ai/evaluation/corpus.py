"""Synthetic demo corpus and 20 labelled questions. Every name, email and figure here is invented."""

DOCUMENTS: dict[str, str] = {
    "refund-policy.txt": """Refund Policy 2027
Customers may request a full refund within 14 days of purchase.
Annual plans are refunded pro rata after the first 14 days, minus a 10 percent processing fee.
Refunds are paid to the original payment method within 5 business days.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com
Action: Finance team updates the refund calculator before March 1, 2027.""",
    "refund-policy-v2.txt": """Refund Policy 2028
Customers may request a full refund within 30 days of purchase.
Annual plans are refunded pro rata after the first 30 days with no processing fee.
Refunds are paid to the original payment method within 3 business days.
Contact: Amina Yusuf, Billing Lead, amina.yusuf@example.com""",
    "security-handbook.txt": """Security Handbook
Passwords must be at least 12 characters and are stored with Argon2id.
Laptops must use full disk encryption and lock after 5 minutes of inactivity.
Security incidents must be reported to the security desk within 1 hour.
Contact: Daniel Okafor, Security Officer, daniel.okafor@example.com
Phishing training happens every quarter; the next session is on April 15, 2027.
Action: IT rotates the VPN certificates before June 30, 2027.""",
    "onboarding-guide.txt": """Onboarding Guide
New employees receive their laptop on the first day and a buddy for the first two weeks.
The probation period lasts 90 days with a review meeting at day 45.
Payroll runs on the 25th of every month.
Contact: Leila Hassan, People Partner, leila.hassan@example.com
Action: Managers book the day 45 review before the employee starts.""",
    "travel-policy.txt": """Travel Policy
Economy class is required for flights under 6 hours.
Hotel costs are capped at 180 euros per night in capital cities.
Expense claims must be submitted within 30 days with receipts attached.
Meals are reimbursed up to 45 euros per day.
Contact: Omar Farah, Travel Desk, omar.farah@example.com""",
    "product-roadmap.txt": """Product Roadmap
The mobile app beta launches on May 20, 2027.
Offline mode is planned for the third quarter.
Single sign-on with SAML ships to enterprise customers first.
The public API rate limit will increase to 600 requests per minute.
Action: Product team publishes the beta release notes before May 18, 2027.""",
}

# (question, document that answers it, phrase the supporting passage must contain)
QUESTIONS: list[tuple[str, str, str]] = [
    ("How many days do customers have to request a full refund in the 2027 policy?", "refund-policy.txt", "within 14 days"),
    ("What processing fee applies to annual plan refunds?", "refund-policy.txt", "10 percent processing fee"),
    ("How quickly are refunds paid to the original payment method?", "refund-policy.txt", "business days"),
    ("Who is the billing lead contact?", "refund-policy.txt", "Amina Yusuf"),
    ("What is the minimum password length?", "security-handbook.txt", "12 characters"),
    ("How are passwords stored?", "security-handbook.txt", "Argon2id"),
    ("When must laptops lock after inactivity?", "security-handbook.txt", "5 minutes"),
    ("How fast must security incidents be reported?", "security-handbook.txt", "within 1 hour"),
    ("When is the next phishing training session?", "security-handbook.txt", "April 15, 2027"),
    ("How long is the probation period for new employees?", "onboarding-guide.txt", "90 days"),
    ("When is the probation review meeting?", "onboarding-guide.txt", "day 45"),
    ("On which day does payroll run?", "onboarding-guide.txt", "25th"),
    ("How long does a new employee have a buddy?", "onboarding-guide.txt", "two weeks"),
    ("Which flights require economy class?", "travel-policy.txt", "under 6 hours"),
    ("What is the hotel cap per night in capital cities?", "travel-policy.txt", "180 euros"),
    ("Within how many days must expense claims be submitted?", "travel-policy.txt", "within 30 days"),
    ("How much are meals reimbursed per day?", "travel-policy.txt", "45 euros"),
    ("When does the mobile app beta launch?", "product-roadmap.txt", "May 20, 2027"),
    ("What will the public API rate limit increase to?", "product-roadmap.txt", "600 requests"),
    ("Which customers get single sign-on with SAML first?", "product-roadmap.txt", "enterprise customers"),
]
