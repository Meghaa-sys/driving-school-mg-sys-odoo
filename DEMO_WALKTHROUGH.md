# First Gear demo checklist

**Allow 10–12 minutes.** Follow one learner, Asha, through her first driving lesson with Ravi. Use fictional details in a demo environment. Refresh the destination tab after another role makes a change.

## Before presenting

- [ ] Open three independent tabs. Use `/admin` for the administrator and `/register` for the instructor and learner. Returning school users sign in at `/`.
- [ ] Have a working admin login, two unused demo email addresses and passwords of at least 12 characters ready. Use a unique course name for each rehearsal.
- [ ] Prepare a fallback instructor and learner with an earlier **Booked** lesson whose end time has passed. Create and assign it while it is still in the future. Leave it booked until you demonstrate completion.
- [ ] Rehearse the short live booking below. If you prefer to avoid timing a live lesson, book a normal future lesson and use the fallback pair for the completion and progress steps. Introduce them as an example from earlier today.

## 0–3 minutes · Set up the school

> “First Gear connects the school office, instructor and learner. I'll follow Asha from admission to her first lesson and show where her payment and feedback appear.”

1. **Admin → Overview.** Point out total learners, active instructors, today's schedule, completed lessons, revenue and outstanding fees. Note the starting totals.
2. **Courses → Add course.** Create City Driving Demo for ₹7,500 with 20 lessons of 45 minutes each. Use **Edit** to add a description.
3. **Instructors → Add instructor.** Enter Ravi's name, phone and demo email. In the instructor tab, register as Instructor with the same email. Show **Account code** on Overview. Verify the person, then use **Link registration** on Ravi's admin row. Enter the code and click **Refresh records** in his tab.
4. **Learners → Add learner.** Enter Asha's name, phone, email, address and joining date. Select City Driving Demo and Ravi. Search for Asha by phone and show her ₹7,500 balance. Register her as Learner, link her code the same way and refresh her records. Show 0 completed and 20 remaining.

## 3–7 minutes · Book, pay and change a booking

5. **Admin → Lesson schedule → Add slot.** Create tomorrow's slots for Ravi at 10:00–10:45 and 11:00–11:45. Show **Edit** while a slot is available. Try 10:15–11:00 to demonstrate overlap rejection. Close the rejected form.
6. **Admin → Add slot.** For the live demonstration only, create a one-minute slot starting about three minutes from now. For example, at 10:00 choose 10:03–10:04. Switch to Asha immediately.
7. **Learner → Overview.** Select today's date under **Available slots** and use **Refresh availability** if needed. Choose Ravi's short slot → **Book slot → Confirm booking** before it starts. Open **My lessons** and filter by **Booked**.
8. **Admin → Payments → Add payment.** Record ₹3,000 for Asha by UPI with today's date and “First instalment” in Notes. Show the entry in **Learners → History** and then in **Learner → Payments**. Point out ₹7,500 fee, ₹3,000 paid and ₹4,500 outstanding. The admin records a payment received separately.
9. **Admin → Lesson schedule → Available → Assign.** Assign tomorrow's 10:00 slot to Asha. In **Learner → My lessons**, cancel only tomorrow's 10:00 booking. Show it under **Cancelled**. It stays in history and does not reopen. Use **Book a lesson** to filter by tomorrow and book 11:00 instead.

## 7–10 minutes · Teach and review progress

10. **Instructor → Overview → My lessons.** Show Ravi's assigned learner count, today's lesson and tomorrow's booking. Filter by **Booked**, open **Details** and show the learner, phone, course and time.
11. **Instructor → Add insight.** Save “Start next lesson with hill starts.” Show it on Ravi's other booking with Asha. Explain that only Ravi can see it. Use **Edit** to update it or clear the text to reveal **Clear insight**.
12. **Instructor → My lessons → Complete.** Choose today's short booking once its end time has passed. Change the filter to **Completed** to find it again. Use **Progress note** to save “Smooth starts today. Practise checking mirrors before turning.” An admin can also complete an ended booking.
13. **Learner → My lessons → Completed → View note.** Open **My progress** to show the dated feedback, 1 lesson completed and 19 remaining. The private hill-start reminder is absent. Tomorrow's booking is still scheduled.

## 10–12 minutes · Close the loop

14. **Admin → Payments.** Optionally try ₹4,501 to show overpayment rejection. Record the remaining ₹4,500 by cash or card. Show both instalments in **Learners → History** and the zero balance in **Learner → Payments**.
15. **Admin → Overview.** With only this scenario running, the school has one extra learner, one extra instructor, one more completed lesson and ₹7,500 more revenue. Outstanding fees are back to the starting total. Sign out using the profile at the bottom of the sidebar.

> “Asha can see what she has paid, what she should practise and when she drives next. Ravi has his teaching notes, and the office can reconcile both instalments against the same enrolment.”

## Extra features to show after the main story

- **Self-enrolment.** Use a different, unlinked learner and a spare future slot. Register, choose a course under **All courses**, select **Book slot**, then **Enrol and book**. Show the new learner in the admin list and the full fee due. No money changes hands. Anyone already enrolled by the office should link the existing record first to avoid a duplicate.
- **Record maintenance.** Use spare records to show **Edit → Deactivate → Reactivate** for courses, instructors and learners. On an unassigned spare slot, show **Cancel** and then **Delete**. A slot with a learner attached cannot be deleted.
- **Account access.** Point out **Reset password** and **Unlink account** on a linked school login. Both end the existing school session. Use a spare account for a live demonstration. For a verified Supabase account, show **Link Supabase account** and the separate `/existing` sign-in route.
