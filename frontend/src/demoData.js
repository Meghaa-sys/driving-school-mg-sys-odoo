const instructors = [
  'Ravi Kumar', 'Meera Rao', 'Adil Khan', 'Lakshmi Menon', 'Vikram Shetty',
  'Priya Joseph', 'Rohan Desai', 'Divya Prasad', 'Arun Iyer', 'Farah Ali',
];
const firstNames = [
  'Asha', 'Arjun', 'Diya', 'Kabir', 'Ananya', 'Ishaan', 'Nisha', 'Dev', 'Sneha', 'Ajay',
  'Kavya', 'Rishi', 'Tara', 'Rahul', 'Neha', 'Kiran', 'Maya', 'Siddharth', 'Riya', 'Nikhil',
  'Anjali', 'Dhruv', 'Sana', 'Abhay', 'Leela',
];
const surnames = ['Nair', 'Shah', 'Das', 'Patel', 'Gowda', 'Roy', 'Reddy', 'Singh'];
const areas = ['Indiranagar', 'Jayanagar', 'HSR Layout', 'Koramangala', 'Whitefield', 'Malleshwaram'];
const catalogue = [
  ['Car Learner', 7500, 45, 20, 'Manual car basics, junctions and everyday traffic.'],
  ['Two-Wheeler', 3500, 30, 10, 'Balance, turns and braking on a scooter.'],
  ['Car + Licence', 10500, 45, 20, 'Driving practice and preparation for the licence test.'],
  ['Automatic Car', 8500, 45, 16, 'Learn automatic controls and navigate city routes.'],
  ['City Refresher', 4500, 60, 8, 'Rebuild confidence after a break from driving.'],
  ['Highway Driving', 6000, 60, 10, 'Practise merging, lane changes and exits.'],
  ['Parking Skills', 3000, 30, 8, 'Reverse parking, parallel parking and tight turns.'],
  ['Defensive Driving', 6500, 60, 12, 'Spot hazards and plan ahead in busy traffic.'],
  ['Hill Driving', 5500, 45, 10, 'Practise hill starts, bends and controlled descents.'],
  ['Car Intensive', 9500, 60, 14, 'Longer practice sessions for busy learners.'],
];
const feedback = [
  'Good control at low speeds. Practise smooth stops next.',
  'Mirror checks are more consistent. Keep checking before turning.',
  'Steady turns today. Leave a little more room at junctions.',
  'Good awareness of pedestrians at crossings.',
  'Smooth braking today. Keep watching the traffic ahead.',
  'Lane position improved. Remember to check blind spots.',
  'Confident at roundabouts. Keep signalling before each exit.',
];

const pad = value => String(value).padStart(2, '0');
export const localDate = date => [date.getFullYear(), pad(date.getMonth()+1), pad(date.getDate())].join('-');

function person(type, index, name) {
  const id = type + (index + 1);
  return {
    id, name, is_active: true, email: id + '@example.invalid',
    phone: '000' + (type === 'instructor' ? '1' : '2') + String(index+1).padStart(6, '0'),
  };
}

export function createDemoData(now = new Date()) {
  function day(offset) {
    const date = new Date(now);
    date.setDate(date.getDate() + offset);
    return localDate(date);
  }
  const courses = catalogue.map(([name, fee, duration, total_lessons, description], i) =>
    ({id: 'course'+(i+1), name, fee, duration, total_lessons, description, is_active: true}));
  const teachers = instructors.map((name, i) => person('instructor', i, name));
  const learners = [], slots = [], payments = [];
  const insights = new Map();

  function addSlot(instructor, learner, offset, hour, duration, status, progress_note = '') {
    slots.push({
      id: 'slot'+(slots.length+1), instructor, learner, lesson_date: day(offset), status, progress_note,
      start_time: pad(hour)+':00', end_time: pad(hour+Math.floor(duration/60))+':'+pad(duration%60),
    });
  }
  function pay(learner, offset, amount, payment_method, notes) {
    payments.push({id: 'payment'+(payments.length+1), learner, payment_date: day(offset), amount, payment_method, notes});
  }

  surnames.forEach((_, s) => firstNames.forEach((first, f) => {
    const i = s * firstNames.length + f;
    const surname = surnames[(s + f * 3) % surnames.length];
    const teacher = i % teachers.length;
    const instructor = teachers[teacher].id;
    // Each instructor rotates four groups of five learners, one group per day.
    const position = Math.floor(i / teachers.length);
    const course = courses[(position + teacher * 3) % courses.length];
    const next = Math.floor(position / 5);
    const hour = [8, 9, 10, 14, 16][position % 5];
    const completed = 1 + (i * 3 + 2) % 7;
    const joined = next - completed * 4 - 2;
    const learner = {
      ...person('learner', i, first+' '+surname), course: course.id, instructor, joined_date: day(joined),
      address: (i+1) + ', ' + areas[i % areas.length] + ', Bengaluru',
    };
    learners.push(learner);
    for (let n = 0; n < completed; n++) {
      addSlot(instructor, learner.id, next - 4*(completed-n), hour, course.duration, 'completed', feedback[n]);
    }
    if ((position + teacher) % 5 === 0) addSlot(instructor, learner.id, -1, hour+1, course.duration, 'cancelled');
    for (let n = 0; n < Math.min(3, course.total_lessons-completed); n++) {
      addSlot(instructor, learner.id, next+4*n, hour, course.duration, 'booked');
    }
    if (i % 3 === 0) insights.set(instructor+'/'+learner.id, 'Start with mirror checks and junction practice.');
    if (i % 6 !== 5) {
      const method = ['upi', 'card', 'cash'][i % 3];
      const amount = i % 6 === 1 ? course.fee : course.fee / 2;
      pay(learner.id, joined, amount, method, amount === course.fee ? 'Full course fee' : 'First instalment');
      if (i % 6 === 2 || i % 6 === 3) pay(learner.id, joined+2, course.fee-amount, 'upi', 'Final instalment');
    }
  }));
  for (const teacher of teachers) {
    for (let offset = 0; offset < 14; offset++) {
      for (const hour of [11, 15, 17]) {
        if (offset || hour > now.getHours()) addSlot(teacher.id, null, offset, hour, 45, 'available');
      }
    }
  }
  return {courses, instructors: teachers, learners, slots, payments, insights};
}
