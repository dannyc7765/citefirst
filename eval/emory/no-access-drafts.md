# Questions drafted without seeing the pages

Drafted by Claude Sonnet 5.5 on 2026-12-12 in one API call that held only the prompt below. 50 of them are in `test.csv`.

## Prompt

You are helping to test a question-answering app for undergraduate computer science students at Emory University. It answers from web pages about the CS department and Emory College's academic policies. You have NOT seen the pages. Here are their names and titles:

- college-absences: Absences
- college-academicstanding: Academic Standing
- college-auditcourses: Audit Courses
- college-cancellations: Cancellations
- college-changingcourses: Changing Courses
- college-conduct: Undergraduate Code of Conduct
- college-degreereqs: Degree Requirements
- college-degreetracker: Degree Tracker
- college-financialaid: Financial Aid
- college-grading: Grading System
- college-graduation: Graduation Requirements
- college-honorcode: Honor Code
- college-independentstudy: Independent Study
- college-leaveofabsence: Involuntary Leave of Absence and Return
- college-pe-waiver-veterans: PE Waiver for ROTC Participants, Military Service Members, and Veterans
- college-repeatingcourses: Repeating Courses
- college-residency: Residence Requirements
- college-retroactive-academic-relief: Retroactive Academic Relief Policy
- college-satisfactory-unsatisfactory-courses: Satisfactory/Unsatisfactory Option
- college-student-complaints: Student Complaints Procedure
- college-transcripts: Official Transcripts
- college-transient-study: Transient Study (study at other colleges)
- cs-academic-integrity: Academic Integrity
- cs-advisors-contacts: Advisors and Contacts
- cs-ba: CS BA
- cs-bs-ai-concentration: CS BS, AI Concentration
- cs-bs: CS BS
- cs-declaring-a-major-minor: Declaring a Major/Minor
- cs-economics-computer-science: Econ/CS BA
- cs-faqs: FAQS for CS Students
- cs-math-cs-major: Math/CS BS
- cs-overview: Undergraduate Overview
- degreereqs-dual: Degree Requirements: Dual and Extended Degree Programs
- degreereqs-programs: Degree Requirements: Programs of Study
- honorcode-appendices: Honor Code: Appendices
- honorcode-procedures: Honor Code: Procedures

Write 70 questions that real students might type into the app. Spread them over the pages, with more for the longer topics (honor code and its procedures, academic standing, leave of absence, CS majors, CS FAQs, transfer and transient credit, graduation). Write them the way students type: short, casual, mostly lower case, some with a personal situation. Make them specific: each should have one clear answer (a number, a date, a person, a yes or no), and not be "tell me about X". Do not try to guess whether the pages answer them. Do not repeat a question.

Output only lines in the form: page-name | question

## Reply

college-absences | do i have to tell my professor if i miss class for a religious holiday
college-absences | who do i contact if i'm going to miss more than a week for a medical issue
college-academicstanding | what gpa do i need to stay in good academic standing
college-academicstanding | how many credits do i need to complete each semester to not be on probation
college-academicstanding | i got placed on academic warning, does that show on my transcript
college-academicstanding | what happens if i'm on probation two semesters in a row
college-academicstanding | can i be dismissed after one bad semester
college-academicstanding | is the deans list based on semester gpa or cumulative
college-auditcourses | can i audit a class and still get credit for it
college-auditcourses | is there a deadline to change a class to audit
college-cancellations | what happens if i cancel all my classes mid semester
college-changingcourses | what's the last day to drop a class without a W
college-changingcourses | do i need my advisor's approval to add a class after the deadline
college-conduct | who handles conduct violations that aren't honor code stuff
college-degreereqs | how many credits do i need to graduate from emory college
college-degreereqs | do i need a foreign language for the BS in cs
college-degreetracker | where do i find my degree tracker
college-financialaid | does my financial aid change if i drop below 12 credits
college-grading | does an A- count as 3.7 or 4.0
college-grading | how long do i have to finish an incomplete
college-graduation | what gpa do i need to graduate
college-graduation | when do i have to apply for graduation
college-graduation | how many classes can i take pass/fail and still graduate
college-graduation | can i walk at commencement if i'm one class short
college-honorcode | what's the penalty for plagiarism under the honor code
college-honorcode | do i have to report a classmate if i see them cheating
college-honorcode | does the honor code apply to take home exams
college-independentstudy | how many independent study credits can i count toward my degree
college-leaveofabsence | who decides if i have to take an involuntary leave of absence
college-leaveofabsence | what do i need to submit to return after an involuntary leave
college-leaveofabsence | can i appeal an involuntary leave decision
college-leaveofabsence | do i get tuition refunded if i'm placed on involuntary leave
college-leaveofabsence | how long can i be on involuntary leave before i have to reapply
college-pe-waiver-veterans | i'm a veteran, do i still need PE credits
college-repeatingcourses | if i retake a class does the old grade get removed from my gpa
college-repeatingcourses | how many times can i repeat a course
college-residency | how many semesters do i have to be at emory to graduate
college-residency | do my last 30 credits have to be at emory
college-retroactive-academic-relief | how do i apply for retroactive withdrawal
college-retroactive-academic-relief | what's the deadline to ask for retroactive academic relief
college-satisfactory-unsatisfactory-courses | can i take a cs major class s/u
college-satisfactory-unsatisfactory-courses | what grade counts as S
college-student-complaints | how do i file a complaint about a professor
college-transcripts | how do i order an official transcript
college-transient-study | can i take summer classes at another school and transfer them
college-transient-study | do i need approval before taking a transient course
college-transient-study | what grade do i need to get transfer credit for a class taken elsewhere
college-transient-study | how many transfer credits can i apply to my degree
college-transient-study | will transient grades count in my emory gpa
cs-academic-integrity | can i use chatgpt on cs homework
cs-academic-integrity | am i allowed to look at old solutions from previous semesters
cs-academic-integrity | can i work with a friend on a cs 170 project
cs-advisors-contacts | who is the director of undergraduate studies for cs
cs-advisors-contacts | who do i email about cs major advising
cs-ba | how many credits are needed for the cs ba
cs-ba | does the cs ba require calculus
cs-bs-ai-concentration | what courses do i need for the ai concentration
cs-bs | how many upper level cs electives do i need for the bs
cs-bs | is cs 253 required for the bs
cs-bs | can i count a 100 level course as an elective
cs-declaring-a-major-minor | when can i declare a cs major
cs-declaring-a-major-minor | what grade do i need in cs 171 to declare
cs-economics-computer-science | what math classes does the econ/cs ba require
cs-faqs | can i double major in cs and another subject
cs-faqs | can ap credit count for cs 170
cs-faqs | how do i get into a full cs class
cs-faqs | can i do research for credit in cs
cs-math-cs-major | how many math courses are required for math/cs
cs-overview | what's the difference between the cs ba and bs
degreereqs-dual | how does the 3-2 dual degree program work
degreereqs-programs | can i do a minor and a major at the same time
honorcode-appendices | what is the definition of plagiarism in the honor code
honorcode-procedures | how long do i have to respond to an honor code charge
honorcode-procedures | can i have an advisor with me at an honor council hearing
honorcode-procedures | what happens if i'm found responsible at an honor hearing

## Second prompt, in the same conversation

Write 60 more, with no repeats. This time ask about finer details: fees, forms, deadlines, who signs, how long something takes, exceptions, what happens next, effects on aid, housing, visas or transcripts. Same form.

## Second reply

college-absences | does a doctor's note have to be on letterhead to excuse a missed exam
college-absences | how many days before a religious holiday do i need to email my professor
college-academicstanding | if i'm on probation can i still hold an officer position in a club
college-academicstanding | does academic probation affect my merit scholarship
college-academicstanding | how long do i have to raise my gpa after being put on warning
college-academicstanding | can an f1 student on probation lose their visa status
college-auditcourses | is there a fee to audit a course
college-auditcourses | will an audited class show up on my transcript
college-cancellations | do i get a tuition refund if i cancel my enrollment after week 3
college-cancellations | who has to sign the cancellation form
college-cancellations | do i lose my campus housing if i cancel my registration
college-changingcourses | is there a fee for adding a class late
college-changingcourses | what form do i need to drop a class after the deadline
college-changingcourses | will a W affect my financial aid
college-financialaid | does dropping a class affect my emory scholarship renewal
college-financialaid | how many credits do i need to keep my aid if i'm on a reduced course load
college-grading | how many days after grades post can i appeal a grade
college-grading | does a W count in my gpa
college-grading | when does an incomplete turn into an F
college-graduation | what's the deadline to submit the application to graduate for may
college-graduation | is there a fee to apply for graduation
college-graduation | how long after graduation does it take to get my diploma
college-graduation | can i change my graduation date after applying
college-honorcode | does an honor code violation show up on my transcript
college-honorcode | how long is an honor code record kept
college-honorcode | can an honor code violation affect my grad school applications
college-independentstudy | who has to sign the independent study form
college-independentstudy | what's the deadline to register for an independent study
college-leaveofabsence | will my housing be canceled if i'm put on involuntary leave
college-leaveofabsence | do i get w's on my transcript if the leave starts mid semester
college-leaveofabsence | how long does it take to review a return request after leave
college-leaveofabsence | what happens to my visa if i'm an international student on involuntary leave
college-pe-waiver-veterans | what documents do i submit for the pe waiver
college-pe-waiver-veterans | who approves the pe waiver for rotc students
college-repeatingcourses | do repeated courses count twice toward credit hours
college-repeatingcourses | can i repeat a course i passed with a C
college-residency | do study abroad credits count toward residency
college-retroactive-academic-relief | does retroactive withdrawal remove the tuition charge
college-retroactive-academic-relief | how many times can i use retroactive academic relief
college-retroactive-academic-relief | how long does it take to get a decision on retroactive relief
college-satisfactory-unsatisfactory-courses | what's the deadline to switch a class to s/u
college-satisfactory-unsatisfactory-courses | how many s/u credits can i take per semester
college-student-complaints | how long does the school have to respond to a formal complaint
college-transcripts | how much does an official transcript cost
college-transcripts | how long does it take to get an official transcript sent
college-transcripts | can i get a transcript if i have a hold on my account
college-transient-study | what form do i fill out for transient study over the summer
college-transient-study | does the other school need to send my transcript directly to emory
college-transient-study | can i take a transient class if i'm on probation
cs-advisors-contacts | what are the office hours for cs advising
cs-declaring-a-major-minor | what form do i need to declare the cs minor
cs-declaring-a-major-minor | who signs off on my major declaration
cs-faqs | can i take cs 253 and cs 255 in the same semester
cs-faqs | do transfer credits count for cs electives
honorcode-procedures | how many days does the honor council have to schedule a hearing
honorcode-procedures | can i appeal an honor council decision and by when
honorcode-procedures | will my professor be told the outcome of the hearing
honorcode-appendices | what are the sanctions listed for a first offense
