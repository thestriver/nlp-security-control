Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

Table of Contents
1 Natural Language Security Control — Take-Home ....................................................1
1.1 Task ...............................................................................................................1
1.2 What We’re Looking For...................................................................................2
1.2.1 Core Requirements ..................................................................................2
1.2.2 NLP Approach..........................................................................................3
1.2.3 Microservice Quality (The Good Stuff)........................................................3
1.3 Example Commands to Handle........................................................................3
1.4 API Expectations .............................................................................................3
1.5 Frontend Requirements...................................................................................4
1.6 Docker & Setup...............................................................................................4
1.7 Time Expectations...........................................................................................5
1.8 Evaluation ......................................................................................................5
1.9 Bonus Points ..................................................................................................5
1.10 Sharing Your Results .......................................................................................5
1.11 Questions?.....................................................................................................6

1 Natural Language Security Control — Take-Home
1.1 Task
Build a Dockerized, well-tested solution with a REST API and a minimal React front end.
Users will type natural language commands in various forms, like “arm the system,”
“please activate the alarm,” or “add a temporary user with this PIN.”

Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

For example, they might say something as detailed as, “My mother-in-law is coming to stay
for the weekend and I’d like to make sure she can arm and disarm our system using
passcode 1234.”
The back end should use some basic NLP or a language model to interpret these variations
and map them to REST API endpoints that simulate a security system:

• POST /api/arm-system
• POST /api/disarm-system
• POST /api/add-user with a payload including the PIN and optionally start and end
time
• POST /api/remove-user
• GET /api/list-users

Data Storage: Just use in-memory data structures (Map, array, etc.) to store users and
system state. No database needed.
Include a README with a TL;DR for easy system verification.
Extra points if the backend is a quality microservice.
1.2 What We’re Looking For
1.2.1 Core Requirements
• Natural Language Understanding: Handle variations like “arm the system,”
“activate alarm,” “lock it down”
• Entity Extraction: Pull out names, PINs, time ranges from free-form text
• REST API: Clean endpoints that your NLP layer calls
• React Frontend: Simple UI to type commands and see results
• Docker Setup: docker compose up should just work
• Testing: Unit tests, integration tests, and E2E tests for key flows

Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

1.2.2 NLP Approach
Choose a strategy that can handle the natural language variations shown in the examples.
Consider trade-offs like accuracy, speed, complexity, and external dependencies. Make
sure your solution can be tested offline.
1.2.3 Microservice Quality (The Good Stuff)
• Configuration: Environment variables, sensible defaults
• Logging: Structured logs, correlation IDs for request tracing
• Health Checks: /healthz endpoint, proper Docker health checks
• Error Handling: Consistent JSON error responses
• Security: Don’t log full PINs, basic input validation
1.3 Example Commands to Handle
"arm the system"
"please activate the alarm to stay mode"
"turn off the alarm now"
"add user John with pin 4321"
"add a temporary user Sarah, pin 5678 from today 5pm to Sunday 10am"
"remove user John"
"show me all users"
"My mother-in-law is coming to stay for the weekend, make sure she can arm an
d disarm our system using passcode 1234"
1.4 API Expectations
Your NLP should map commands to these endpoints:
ARM_SYSTEM
POST /api/arm-system
{ "mode": "away" | "home" | "stay" } # default: "away"
DISARM_SYSTEM
POST /api/disarm-system
{}

Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

ADD_USER
POST /api/add-user
{
"name": "string",
"pin": "string",
"start_time": "ISO datetime or null",
"end_time": "ISO datetime or null",
"permissions": ["arm", "disarm"]
}
REMOVE_USER
POST /api/remove-user
{ "name": "string" } # or { "pin": "string" }
LIST_USERS
GET /api/list-users
# Returns users with masked PINs for security
1.5 Frontend Requirements
Keep it simple but functional: - Text input for commands - Submit button - Results area
showing: - What you typed - How the NLP interpreted it - What API call was made - The
response - Basic error handling
1.6 Docker & Setup
Should be dead simple:
git clone <your-repo>
cd your-project
docker compose up --build
# Verify it works
curl localhost:8080/healthz
curl -X POST localhost:8080/nl/execute \
-H "Content-Type: application/json" \
-d '{"text":"arm the system"}'

Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

# Check the UI
open http://localhost:3005 # or whatever port
1.7 Time Expectations
This isn’t meant to be a massive project. We recommend timeboxing yourself to about 2
hours while working with an AI coding assistant. Focus on: - Clean, working code over
fancy features - Good architecture that’s easy to understand - Proper testing for the core
functionality - Documentation so we can actually run it
Think “production-ready MVP” rather than “demo hack.”
1.8 Evaluation
We’ll look at: - Does it work? Can we run the commands above and get sensible results? -
Code quality: Is it clean, well-structured, testable? - Architecture: Good separation of
concerns, proper error handling? - Testing: Are the important parts tested? -
Documentation: Can we figure out how to run and use it?
1.9 Bonus Points
• LLM integration that actually works
• Sophisticated time parsing (“this weekend,” “next Tuesday 5pm”)
• Nice UI touches (command history, example commands)
• Comprehensive logging and monitoring
• Creative command understanding (“sesame open” → disarm)
1.10 Sharing Your Results
When you’re finished with the assignment, please share your GitHub repository with us.
Make sure to:
• Push all your code to a public GitHub repository
• Include a comprehensive README with setup instructions
• Ensure docker compose up --build works out of the box
• Include your test suite and instructions on how to run tests
• Document any assumptions or design decisions you made

Senior Software Engineer: Take Home Coding Assessment
Note: This assignment should take 2-3 hours to complete, please submit within two days

• Include examples of commands that work well with your system
We’ll clone your repo and test it locally, so please double-check that everything works on a
fresh checkout!
1.11 Questions?
This is intentionally somewhat open-ended. Use your judgment on implementation details.
The goal is to see how you approach a realistic but constrained problem.