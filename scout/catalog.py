"""Suggested roles and locations for the UI dropdowns.

Picking from a list avoids typos ("data analyse") that would make Adzuna return poor matches.
The dropdowns still accept a typed value, so the lists are suggestions, not limits. Generic
titles ("Engineer", "Manager") are kept on purpose: they show the clarifying pause.
"""

ROLES = sorted([
    # generic on purpose: the agent asks which kind
    "Engineer", "Manager", "Analyst", "Developer", "Designer", "Consultant",
    # data & analytics
    "Data Analyst", "Data Scientist", "Data Engineer", "Business Analyst",
    "Business Intelligence Analyst", "Machine Learning Engineer", "AI Engineer",
    # software & IT
    "Software Engineer", "Frontend Developer", "Backend Developer", "Full Stack Developer",
    "Java Developer", "Python Developer", ".NET Developer", "Mobile Developer", "iOS Developer",
    "Android Developer", "DevOps Engineer", "Cloud Engineer", "Site Reliability Engineer",
    "QA Engineer", "Cyber Security Analyst", "Network Engineer", "Database Administrator",
    "IT Support Specialist", "Solutions Architect",
    # product & design
    "Product Manager", "Project Manager", "Program Manager", "Scrum Master",
    "UX Designer", "UI Designer", "Graphic Designer",
    # business functions
    "Sales Executive", "Account Manager", "Business Development Manager", "Customer Success Manager",
    "Marketing Manager", "Digital Marketing Specialist", "Content Writer", "SEO Specialist",
    "HR Manager", "Recruiter", "Talent Acquisition Specialist", "Accountant", "Financial Analyst",
    "Operations Manager", "Supply Chain Manager", "Customer Service Representative",
    # other engineering & healthcare & trades
    "Mechanical Engineer", "Civil Engineer", "Electrical Engineer", "Chemical Engineer",
    "Registered Nurse", "Pharmacist", "Medical Assistant", "Teacher",
    "Truck Driver", "Warehouse Associate", "Electrician",
], key=str.lower)

LOCATIONS = [
    # India
    "Bangalore, India", "Mumbai, India", "Delhi, India", "Hyderabad, India", "Chennai, India",
    "Pune, India", "Kolkata, India", "Gurgaon, India", "Noida, India", "India",
    # United States
    "Texas, USA", "California, USA", "New York, USA", "Austin, TX, USA", "Dallas, TX, USA",
    "Houston, TX, USA", "San Francisco, CA, USA", "Los Angeles, CA, USA", "Seattle, WA, USA",
    "Chicago, IL, USA", "Boston, MA, USA", "New York City, NY, USA", "Atlanta, GA, USA",
    "United States",
    # United Kingdom & Europe
    "London, UK", "Manchester, UK", "Edinburgh, UK", "United Kingdom",
    "Berlin, Germany", "Munich, Germany", "Paris, France", "Amsterdam, Netherlands",
    "Madrid, Spain", "Milan, Italy", "Zurich, Switzerland", "Vienna, Austria",
    "Brussels, Belgium", "Warsaw, Poland",
    # rest of the world
    "Singapore", "Sydney, Australia", "Melbourne, Australia", "Toronto, Canada",
    "Vancouver, Canada", "Auckland, New Zealand", "Johannesburg, South Africa",
    "Cape Town, South Africa", "São Paulo, Brazil", "Mexico City, Mexico",
]
