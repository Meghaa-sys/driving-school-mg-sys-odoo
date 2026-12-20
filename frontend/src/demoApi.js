import {createDemoData, localDate} from './demoData.js';

function paginate(rows, url, field = 'results') {
  const page = Number(url.searchParams.get('page')) || 1;
  const size = Number(url.searchParams.get('page_size')) || 20;
  const start = (page-1)*size;
  function link(number) {
    const target = new URL(url);
    target.searchParams.set('page', number);
    return target.href;
  }
  return {
    count: rows.length, [field]: rows.slice(start, start+size),
    previous: page > 1 ? link(page-1) : null, next: start+size < rows.length ? link(page+1) : null,
  };
}

const sum = (rows, key) => rows.reduce((total, row) => total + Number(row[key]), 0);
const active = row => row.is_active;
const starts = slot => new Date(slot.lesson_date+'T'+slot.start_time);
const overlaps = (a, b) => a.id !== b.id && a.status !== 'cancelled' && a.lesson_date === b.lesson_date
  && a.start_time < b.end_time && a.end_time > b.start_time;

// One school per tab. Each instructor preview uses the same slots as the admin.
export function createDemoApi(now = () => new Date()) {
  const data = createDemoData(now());
  const {courses, instructors, learners, slots, payments, insights} = data;
  const student = learners[0];
  const find = (rows, id) => rows.find(row => row.id === id);
  const courseOf = learner => find(courses, learner.course);
  const future = slot => starts(slot) > now();
  const fees = learner => {
    const course_fee = Number(courseOf(learner).fee);
    const total_paid = sum(payments.filter(p => p.learner === learner.id), 'amount');
    return {course_fee, total_paid, outstanding_balance: course_fee - total_paid};
  };
  function lessonDetails(slot, role) {
    const learner = find(learners, slot.learner);
    return {
      ...slot, instructor_name: find(instructors, slot.instructor).name,
      learner_name: learner?.name, learner_phone: learner?.phone, course_name: learner && courseOf(learner).name,
      insight: role === 'instructor' ? insights.get(slot.instructor+'/'+slot.learner) : undefined,
    };
  }

  function read(url, role, resource, id, action, teacher) {
    const today = localDate(now());
    const params = url.searchParams;
    const page = (rows, field) => paginate(rows, url, field);
    const lessons = role === 'admin' ? slots : role === 'instructor'
      ? slots.filter(s => s.instructor === teacher.id) : slots.filter(s => s.learner === student.id);
    const completed_lessons = lessons.filter(s => s.status === 'completed').length;
    const booked = lessons.filter(s => s.status === 'booked');
    const total_lessons = Number(courseOf(student).total_lessons);
    const progress = {total_lessons, completed_lessons, remaining_lessons: Math.max(0, total_lessons-completed_lessons)};

    if (resource === 'dashboard') {
      if (role === 'learner') return {
        learner_name: student.name, course_name: courseOf(student).name,
        ...progress, ...fees(student), upcoming_lessons: booked.filter(future).length,
      };
      const schedule = {
        completed_lessons, todays_lessons: booked.filter(s => s.lesson_date === today).length,
        upcoming_lessons: booked.filter(s => s.lesson_date > today).length,
      };
      if (role === 'instructor') {
        const next = new Map();
        for (const slot of booked) {
          if (new Date(slot.lesson_date+'T'+slot.end_time) <= now()) continue;
          const prior = next.get(slot.learner);
          if (!prior || starts(slot) < starts(prior)) next.set(slot.learner, slot);
        }
        const roster = learners.filter(l => l.instructor === teacher.id || next.has(l.id)).map(l => ({
          id:l.id, name:l.name, course_name:courseOf(l).name, assigned:l.instructor === teacher.id,
          next_lesson:next.get(l.id) || null,
        }));
        return {
          ...schedule, instructor_name: teacher.name, learners:roster,
          total_assigned_learners: roster.filter(l => l.assigned).length,
        };
      }
      const total_revenue = sum(payments, 'amount');
      return {
        ...schedule, total_learners: learners.length, active_learners: learners.filter(active).length,
        total_instructors: instructors.length, active_instructors: instructors.filter(active).length,
        total_courses: courses.length, total_revenue,
        outstanding_fees: learners.reduce((sum, l) => sum + Number(courseOf(l).fee), 0) - total_revenue,
      };
    }
    if (resource === 'courses') return role === 'learner'
      ? {current_course: student.course, courses: courses.filter(c => active(c) || c.id === student.course)}
      : page(courses);
    if (resource === 'instructors') return page(instructors);
    if (resource === 'payments' || action === 'payments') {
      const learner = role === 'learner' ? student : find(learners, id);
      const rows = payments.filter(p => !learner || p.learner === learner.id)
        .sort((a,b) => b.payment_date.localeCompare(a.payment_date));
      if (!learner) return page(rows.map(p => ({...p, learner_name: find(learners, p.learner).name})));
      const totals = fees(learner);
      return role === 'learner' ? {...totals, ...page(rows, 'payments')}
        : {total_paid: totals.total_paid, balance: totals.outstanding_balance, payments: page(rows)};
    }
    if (resource === 'learners') {
      const search = (params.get('search') || '').trim().toLowerCase();
      const result = page(learners.filter(l => [l.name, l.phone, l.email].some(v => v?.toLowerCase().includes(search))));
      result.results = result.results.map(l => ({
        ...l, course_name: courseOf(l).name, instructor_name: find(instructors, l.instructor)?.name,
        balance: fees(l).outstanding_balance,
      }));
      return result;
    }
    if (resource === 'progress') {
      const notes = lessons.filter(s => s.progress_note).sort((a,b) => b.lesson_date.localeCompare(a.lesson_date));
      return {...progress, ...page(notes.map(s => lessonDetails(s, role)), 'notes')};
    }
    if (resource === 'slots' || resource === 'lessons') {
      const rows = id === 'available'
        ? slots.filter(s => s.status === 'available' && future(s) && find(instructors, s.instructor).is_active)
        : lessons;
      const filtered = rows.filter(s => (!params.has('date') || s.lesson_date === params.get('date'))
        && (!params.has('instructor') || s.instructor === params.get('instructor'))
        && (!params.has('status') || s.status === params.get('status')));
      // Show the current schedule first, then history from most recent to oldest.
      filtered.sort((a,b) => {
        const past = a.lesson_date < today;
        if (past !== (b.lesson_date < today)) return past ? 1 : -1;
        return (past ? -1 : 1)*a.lesson_date.localeCompare(b.lesson_date) || a.start_time.localeCompare(b.start_time);
      });
      const result = page(filtered);
      result.results = result.results.map(s => lessonDetails(s, role));
      return result;
    }
    throw new Error('This page is unavailable in the demo.');
  }

  function changeLesson(slot, action, body) {
    if (action === 'progress') slot.progress_note = body.progress_note;
    else if (action === 'insight') insights.set(slot.instructor+'/'+slot.learner, body.insight.trim());
    else if (action === 'complete') {
      if (slot.status !== 'booked' || new Date(slot.lesson_date+'T'+slot.end_time) > now())
        throw new Error('Wait until the lesson ends to complete it.');
      slot.status = 'completed';
    } else if (action === 'cancel') {
      if (!future(slot)) throw new Error('Only future lessons can be cancelled.');
      slot.status = 'cancelled';
    } else if (action === 'book' || action === 'assign-learner') {
      const learner = action === 'book' ? student : find(learners, body.learner);
      if (!future(slot) || slot.status !== 'available' || !learner?.is_active || !find(instructors, slot.instructor).is_active)
        throw new Error('This lesson is unavailable.');
      if (slots.some(s => s.learner === learner.id && overlaps(s, slot)))
        throw new Error('This learner already has a lesson during this time.');
      Object.assign(slot, {learner: learner.id, status: 'booked'});
    } else throw new Error('This lesson action is unavailable in the demo.');
  }

  let sequence = 0;
  function save(resource, id, method, body) {
    const rows = data[resource];
    const current = find(rows, id);
    if (method === 'DELETE') {
      if (resource === 'slots' && !current.learner) rows.splice(rows.indexOf(current), 1);
      else current.is_active = false;
      return;
    }
    const defaults = resource === 'slots' ? {status:'available', learner:null} : {is_active:true};
    const row = {...defaults, ...current, ...body};
    if (resource === 'slots') {
      if (row.status !== 'available') throw new Error('Only available slots can be edited.');
      if (!find(instructors, row.instructor)?.is_active) throw new Error('Choose an active instructor.');
      if (!future(row) || row.end_time <= row.start_time) throw new Error('Choose a valid future time range.');
      if (slots.some(s => s.instructor === row.instructor && overlaps(s, row)))
        throw new Error('This instructor already has a slot during this time.');
      if (row.learner) changeLesson(row, 'assign-learner', body);
    }
    if (resource === 'payments') {
      const balance = fees(find(learners, row.learner)).outstanding_balance;
      if (!(row.amount > 0 && Number(row.amount) <= balance)) throw new Error('Enter a positive amount within the outstanding balance.');
    }
    if (resource === 'courses' && !(row.fee >= 0 && row.duration > 0 && row.total_lessons > 0))
      throw new Error('Check the fee, lesson duration and number of lessons.');
    if (current) Object.assign(current, row);
    else rows.push({...row, id:'new'+(++sequence)});
  }

  return {
    instructors,
    profiles: {admin: {name:'Demo Admin'}, instructor: instructors[0], learner: student},
    request(path, method = 'GET', body = {}, instructorId = instructors[0].id) {
      const url = new URL(path, 'https://demo.invalid');
      const [, , role, resource, id, action] = url.pathname.split('/');
      const teacher = role === 'instructor' && find(instructors, instructorId);
      if (role === 'instructor' && !teacher) throw new Error('Choose a demo instructor.');
      if (method === 'GET') return read(url, role, resource, id, action, teacher);
      if (action && ['slots','lessons'].includes(resource)) {
        const slot = find(slots, id);
        if (!slot || (teacher && slot.instructor !== teacher.id)) throw new Error('Lesson unavailable.');
        return changeLesson(slot, action, body);
      }
      if (role === 'admin' && !action && ['courses','learners','instructors','payments','slots'].includes(resource))
        return save(resource, id, method, body);
      throw new Error('This action is unavailable in the demo.');
    },
  };
}
