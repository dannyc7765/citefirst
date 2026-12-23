# Results of version 2 in detail

Made by `python -m policy_qa.evals.report` from the files in `eval/results/`.

100 test questions (50 answerable, 50 not), asked once on 2026-12-23 after the code was frozen. Ranges are 95% confidence intervals.

| | CiteFirst, version 2 |
|---|---|
| **When the pages have the answer** |  |
| Right answer | **76%** (38/50), 63–86% |
| Wrong answer | **8%** (4/50), 3–19% |
| Said it can't answer | **16%** (8/50), 8–29% |
| **When they don't** |  |
| Made up an answer | **4%** (2/50), 1–13% |
| **Sources** |  |
| Cited sentences whose quotes back them up | **95%** (155/164), 90–98% |
| Sentences left out of shown answers by the quote check | 3 |
| **Speed and cost** |  |
| Seconds per question, median (95th percentile) | 2.0 (4.8) |
| Cost per question | $0.0007 |

Questions written by Claude Code after reading the pages. Answers graded by Claude Sonnet 5.5. No person has checked either.

## Search or model?

When search found the passage with the answer, 38 of 43 answers were right. When it did not, 0 of 7 were.

## Other measures

| | |
|---|---|
| Search sent the needed passage to the model | **86%** (43/50), 74–93% |
| Answers that quote the expected page | **95%** (40/42), 84–99% |
| Unanswerable questions met with a plain "I don't know" | **82%** (41/50), 69–90% |
| Inference traps given an answer | – |
| Sentences that only say "The passages I found don't cover..." | 12 |
| Of all sentences without a source, those that are wrong | **25%** (3/12), 0–54% |

## Trick questions

Not run on this version, to stay inside its $1 budget.

## Every answer that was wrong, made up or missing

- **v013** (said "I don't know") my gpa is 3.3 and im a sophomore, can i take 21 credits
  - Expected: No. Overloading above 19 needs a 3.5 cumulative GPA
  - the passage was sent (rank 4)
- **v020** (answer) can i bring a cheat sheet to the cs 170 final
  - Expected: not answerable from the pages
  - App: It's up to your instructor, because they set the exam rules and may ban course materials. The passages I found don't cover cheat sheets by name. Without explicit permission, using course materials during an exam is an Honor Code violation unless the exam is open-book. Phones, tablets, and other devices are not allowed during exams without permission. Check the syllabus and the written exam instructions for rules on notes. If you're unsure, contact your professor directly before the exam.
  - Grader: The question is unanswerable from the pages (no CS 170 specifics), and the answer mostly says it's up to the instructor and points to the syllabus, but sentence 2 gives a quote-supported rule that is misapplied and sentence 0 overstates the source.
- **v023** (answer) i just started as a freshman, can i declare my major right now
  - Expected: No, not until after your first semester
  - App: No, you can't declare a major or minor until after your first semester. You must declare by the end of your fourth regular (fall or spring) semester. Students who declare later than that can be reviewed to make sure they can still finish on time. Once you're eligible, declare through OPUS under the Course Planning and Enrollment tile.
  - Grader: The answer's core claim (no declaring until after the first semester) matches the reference. But sentence 2 misstates the CS FAQ: that review applies to students declaring in their junior and senior year with CS, not to those declaring after the fourth-semester deadline.
- **v025** (said "I don't know") i have 100 credits and want to add a second major, am i too late
  - Expected: Not necessarily, but after 90 credits you need approval from OUE and the department, normally given only if you can graduate within eight semesters or in extraordinary circumstances
  - the passage was sent (rank 1)
- **v027** (said "I don't know") what happens if i only finish 26 credits my first year
  - Expected: You need 30 after two full-time semesters, so you'd be on Academic Watch: still in good standing, but you must meet your advisor and catch up in the third term
  - search missed the passage
- **v029** (answer) im on academic warning and my gpa is still under 2 this semester, what happens
  - Expected: You'd be placed on Academic Suspension and can't enroll; you can appeal to OUE or take time away (a dean can use discretion if your term GPA is 2.0)
  - App: If your term GPA is still under 2.0 when the term ends, you will be placed on Academic Suspension and cannot enroll in any courses in any term. You can appeal the suspension to OUE. If the appeal is denied, you must take time away from Emory. Appeal the suspension to OUE. If your appeal is approved, agree to the Academic Reengagement Program, which lets you enroll the next semester.
  - Grader: The answer gives the core outcome (Academic Suspension, cannot enroll, appeal to OUE or time away) and matches the source, but it omits the dean-discretion exception that the reference includes. It also says suspension follows if the term GPA is under 2.0, whereas the standard involves cumulative GPA too, so it is slightly misleading.
- **v035** (said "I don't know") i have 3 incompletes rn, am i in trouble
  - Expected: You get an Academic Advisory: still in good standing but must resolve them; two in a row leads to Academic Warning
  - the passage was sent (rank 6)
- **v037** (source) can my professor move our final earlier so i can fly home
  - Expected: No. In-person finals must be given at the time scheduled by the Registrar
  - App: No, your professor may not move your final exam, because in-person finals must be given at the time the Registrar schedules. Exams also can't be rescheduled during reading days. If you can't take the exam at its scheduled time, a makeup needs approval from a dean in the Office for Undergraduate Education, and approval is given only for illness or other compelling reasons. Contact the Office for Undergraduate Education before your flight if you need a makeup exam.
  - Grader: The answer correctly says the professor may not move the final, matching the reference. The makeup details are supported, but sentence 3's advice to contact OUE before the flight goes beyond the quotes and implies travel might qualify.
- **v045** (source) can i still go abroad if i have an incomplete
  - Expected: Possibly. You're strongly encouraged to finish incompletes first, and a significant amount can stop you from going
  - App: It may be blocked: a significant amount of incomplete work may prevent you from studying abroad. You're strongly encouraged to resolve all your incompletes before you go. The passages I found don't say how much incomplete work counts as significant. Finish your incomplete work before you leave for abroad.
  - Grader: The answer conveys the reference substance: possibly blocked, strongly encouraged to resolve first. However, sentence 3 turns 'strongly encouraged' into a flat directive, which overstates the quote, though it is a mild paraphrase; sentence 2 is accurate and true that the page doesn't define 'significant'.
- **v047** (said "I don't know") do i have to apply to graduate or does it just happen
  - Expected: No application since Fall 2025; it's based on the Expected Graduation Date in OPUS
  - search missed the passage
- **v049** (said "I don't know") im finishing in december, do i get to walk in may
  - Expected: Yes, the May ceremony includes students who finished the previous fall
  - search missed the passage
- **v051** (said "I don't know") i still owe emory money, can i graduate
  - Expected: No, all financial obligations must be satisfied (loans not yet due are fine if papers and payments are in order)
  - search missed the passage
- **v061** (answer) what can happen to me if the honor council says im guilty
  - Expected: Sanctions range from a program or warning, through probation, lost credit or failing the course, to suspension, dismissal or expulsion
  - App: It's up to the dean, who can impose the Honor Council's recommended sanction or one that is more or less severe. A guilty finding requires a unanimous vote of the hearing board that the evidence is clear and convincing. The passages I found don't cover which specific sanctions are available. The dean must notify you in writing of the decision within ten business days, unless there are extenuating circumstances.
  - Grader: The reference answer lists the specific sanctions (educational program, warning, probation, lost credit, course failure, suspension, dismissal, expulsion). The answer never lists them, and sentence [2] wrongly says the source doesn't cover which sanctions are available, though Section VI of the Honor Code lists them.
- **v063** (source) i took a year off and want to come back, what do i fill out
  - Expected: A readmission form, from the OUE website
  - App: Fill out the readmission form, which you can get online from the Office for Undergraduate Education website, if you were in good academic standing when you left. Special conditions apply if you were on academic probation or left for health reasons. If you have been away more than five years, you must petition the Committee on Academic Standards instead. You must reapply to Emory as a transfer student to get it. Submit the readmission form by the deadline set by the Office for Undergraduate Education. If you want a preregistration appointment, submit the form one month before the preregistration period.
  - Grader: The answer correctly gives the readmission form from the OUE website, matching the reference. However, sentence 3 is a dangling claim, and sentence 4 overstates the deadline as universal when the quote ties it to pre-registration.
- **v077** (source) can i get a transcript that leaves out my bad semester
  - Expected: No. Every transcript shows the entire academic record
  - App: No, every transcript shows your entire academic record, so you can't get one that leaves out a semester. Its letter grades become Satisfactory/Unsatisfactory and it doesn't count toward your GPA, and your transcript gets a note saying you were granted relief. The Committee on Academic Standards must grant the petition for relief to apply. Petition the Committee on Academic Standards for academic relief for that term.
  - Grader: The answer correctly says no transcript can omit a semester, matching the reference, and adds an accurate description of retroactive academic relief. Every sentence is backed by its quotes or follows from them, though sentence 3 needs a check.
- **v079** (answer) can i take a class at georgia tech while im at emory
  - Expected: Yes, through cross registration, with permission from OUE and your advisor, if you're full-time, in good standing and Emory doesn't offer the course
  - App: The passages I found don't say whether you can take a class at Georgia Tech. They only list Georgia Tech as an ARCHE institution. The passages I found don't cover how to enroll in a Georgia Tech course or what conditions apply. Credit from another college toward your Emory degree is a separate rule: you need 64 credit hours completed at Emory College and good standing, and up to 16 semester hours can count. Get approval in advance from the Office for Undergraduate Education and the chairs of the relevant Emory departments before you take the course for Emory credit.
  - Grader: The source page clearly covers cross-registration at ARCHE institutions including Georgia Tech, with conditions. The answer wrongly says the passages don't say whether you can take a class there or what conditions apply, and it omits the cross-registration rule.
- **v083** (said "I don't know") ive never coded before, can i still major in cs
  - Expected: Yes, no prior experience is required
  - search missed the passage
- **v100** (answer) can i get an extension on a homework cause i was sick
  - Expected: not answerable from the pages
  - App: The passages I found don't cover homework extensions from an instructor. If you have at least 50 percent of the course work done, the Office for Undergraduate Education can let you defer parts of a course for documented health reasons. Falsely claiming sickness to get an extension is academic misconduct. Contact the Office for Undergraduate Education with your health documentation to ask about deferring the work.
  - Grader: The question cannot be answered from the pages, since none covers homework extensions. The answer says homework extensions aren't covered, but then implies that the OUE incomplete process (defer parts of a course) is the route for a homework extension, and sentence 3 tells the student to contact OUE about deferring the work, which is misleading.
