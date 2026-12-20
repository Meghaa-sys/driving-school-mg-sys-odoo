import test from 'node:test';
import assert from 'node:assert/strict';
import {createDemoApi} from '../src/demoApi.js';
import {createDemoData} from '../src/demoData.js';

const clock = () => new Date(2026, 0, 1, 10, 30);

test('the demo has 200 unique learners, 10 instructors and consistent lesson assignments', () => {
  const {learners, instructors, courses, slots} = createDemoData(clock());
  assert.equal(learners.length, 200);
  assert.equal(new Set(learners.map(l => l.name)).size, 200);
  assert.equal(instructors.length, 10);
  assert.equal(courses.length, 10);
  for (const instructor of instructors) {
    assert.equal(learners.filter(l => l.instructor === instructor.id).length, 20);
    const schedule = slots.filter(s => s.instructor === instructor.id && s.status !== 'cancelled')
      .sort((a,b) => (a.lesson_date+a.start_time).localeCompare(b.lesson_date+b.start_time));
    for (let i = 1; i < schedule.length; i++) {
      const prev = schedule[i-1], next = schedule[i];
      assert.ok(prev.lesson_date !== next.lesson_date || prev.end_time <= next.start_time);
    }
  }
  for (const learner of learners) {
    const lessons = slots.filter(s => s.learner === learner.id && s.status !== 'cancelled');
    assert.ok(lessons.some(s => s.status === 'booked') && lessons.some(s => s.status === 'completed'));
    assert.ok(lessons.length <= courses.find(c => c.id === learner.course).total_lessons);
    assert.ok(lessons.every(s => s.instructor === learner.instructor && s.lesson_date >= learner.joined_date));
  }
});

test('all admin pages are reachable and the balances reconcile with the dashboard', () => {
  const {request} = createDemoApi(clock);
  const dashboard = request('/api/admin/dashboard/');
  assert.equal(dashboard.total_learners, 200);
  assert.equal(dashboard.active_instructors, 10);
  const today = request('/api/admin/slots/?date=2026-01-01&status=booked');
  assert.equal(today.count, dashboard.todays_lessons);
  assert.ok(today.count > 0);
  const learners = [];
  let next = '/api/admin/learners/';
  while (next) {
    const page = request(next);
    learners.push(...page.results);
    next = page.next;
  }
  assert.equal(new Set(learners.map(l => l.id)).size, 200);
  assert.equal(learners.reduce((sum, l) => sum+l.balance, 0), dashboard.outstanding_fees);
  const last = learners.at(-1);
  assert.deepEqual(request('/api/admin/learners/?search='+last.phone).results, [last]);
});

test('each instructor sees the same slots as their admin schedule, including newly assigned slots', () => {
  const {request, instructors} = createDemoApi(clock);
  const date = '2026-01-01';
  const lessons = '/api/instructor/lessons/?date='+date;
  const view = (path, instructor) => request(path, 'GET', undefined, instructor.id);
  const [first, second] = instructors;
  const slot = {instructor:second.id, lesson_date:date, start_time:'18:00', end_time:'18:45'};
  request('/api/admin/slots/', 'POST', slot);
  for (const instructor of instructors) {
    const admin = request('/api/admin/slots/?date='+date+'&instructor='+instructor.id);
    const schedule = view(lessons, instructor);
    assert.deepEqual(schedule.results.map(s => s.id), admin.results.map(s => s.id));
    assert.ok(schedule.results.every(s => s.instructor === instructor.id));
    const dashboard = view('/api/instructor/dashboard/', instructor);
    assert.equal(dashboard.instructor_name, instructor.name);
    assert.equal(dashboard.todays_lessons, schedule.results.filter(s => s.status === 'booked').length);
  }
  const added = view(lessons+'&status=available', second).results.find(s => s.start_time === '18:00');
  assert.ok(added);
  assert.ok(!view(lessons, first).results.some(s => s.id === added.id));
  request('/api/admin/slots/'+added.id+'/assign-learner/', 'POST', {learner:'learner1'});
  const booked = view(lessons+'&status=booked', second).results.find(s => s.id === added.id);
  assert.equal(booked.learner_name, 'Asha Nair');
  assert.throws(() => request('/api/instructor/lessons/'+added.id+'/progress/', 'PATCH', {progress_note:'Wrong instructor'}, first.id));
});

test('booking from the slot form updates the roster without reassigning the primary instructor', () => {
  const {request, profiles, instructors} = createDemoApi(clock);
  const roster = instructor => request('/api/instructor/dashboard/', 'GET', undefined, instructor.id).learners;
  const [first, second] = instructors;
  const slot = {instructor:second.id, learner:profiles.learner.id, lesson_date:'2026-01-02',
    start_time:'18:00', end_time:'18:45'};
  const student = teacher => roster(teacher).find(l=>l.id === profiles.learner.id);
  assert.equal(student(second), undefined);
  request('/api/admin/slots/', 'POST', slot);
  assert.ok(student(first).assigned);
  assert.equal(student(second).assigned, false);
  assert.equal(student(second).next_lesson.lesson_date, slot.lesson_date);
  const count = request('/api/admin/slots/').count;
  assert.throws(()=>request('/api/admin/slots/', 'POST', {...slot,instructor:first.id}));
  assert.equal(request('/api/admin/slots/').count, count);
  request('/api/admin/slots/'+student(second).next_lesson.id+'/cancel/', 'POST');
  assert.equal(student(second), undefined);
  const open = request('/api/admin/slots/?status=available&instructor='+second.id).results[0];
  request('/api/admin/slots/'+open.id+'/', 'PATCH', {learner:profiles.learner.id});
  assert.equal(student(second).next_lesson.id, open.id);
});

test('payments and bookings are shared across roles and reset in a new demo', () => {
  const {request, profiles} = createDemoApi(clock);
  const history = '/api/admin/learners/'+profiles.learner.id+'/payments/';
  const before = request(history);
  request('/api/admin/payments/', 'POST', {learner:profiles.learner.id, amount:'100', payment_date:'2026-01-01'});
  assert.equal(request('/api/learner/payments/').outstanding_balance, before.balance-100);
  assert.equal(request(history).total_paid, before.total_paid+100);
  const available = request('/api/learner/slots/available/?page_size=5');
  assert.equal(available.results.length, 5);
  const slot = available.results[0];
  request('/api/learner/slots/'+slot.id+'/book/', 'POST');
  const lesson = request('/api/instructor/lessons/?status=booked').results.find(s => s.id === slot.id);
  assert.equal(lesson.learner_name, profiles.learner.name);
  request('/api/instructor/lessons/'+lesson.id+'/progress/', 'PATCH', {progress_note:'Good turns.'});
  assert.ok(request('/api/learner/progress/').notes.some(n => n.progress_note === 'Good turns.' && !n.insight));
  request('/api/learner/slots/'+slot.id+'/cancel/', 'POST');
  assert.ok(request('/api/learner/lessons/?status=cancelled').results.some(s => s.id === slot.id));
  const fresh = createDemoApi(clock);
  assert.deepEqual(fresh.request(history), before);
  assert.deepEqual(fresh.request('/api/learner/slots/available/?page_size=5'), available);
  assert.throws(() => fresh.request('/api/admin/learners/learner1/account/', 'POST'));
});
