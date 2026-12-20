import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, ArrowRight, BookOpen, Calendar, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, CircleDollarSign, ClipboardList, Clock3, CreditCard, LayoutDashboard, LoaderCircle, LogOut, Menu, Plus, Search, CarFront as SteeringWheel, UserRound, Users, X } from 'lucide-react';
import {DriveScene} from './DriveScene';
import './style.css';
import './login.css';

// Load only one data source. Demo tabs never initialise Supabase or send API requests.
const isDemo = location.pathname.split('/')[1] === 'demo';
const demo = isDemo ? import('./demoApi.js').then(({createDemoApi}) => createDemoApi()) : null;
const API = (import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')).replace(/\/$/, '');
const date = new Date();
const dateStr = d => new Date(d + (String(d).length === 10 ? 'T12:00:00' : '')).toLocaleDateString('en-IN', {day:'numeric', month:'short', year:'numeric'});
const today = () => new Date().toLocaleDateString('en-CA');
const money = n => '₹' + Number(n || 0).toLocaleString('en-IN', {maximumFractionDigits: 2});
const time = t => t ? new Date(`2000-01-01T${t}`).toLocaleTimeString('en-IN',{hour:'numeric', minute:'2-digit'}) : '—';
const pretty = s => String(s || '').replaceAll('_', ' ').replace(/\b\w/g, x => x.toUpperCase());
const initials = s => (s || 'First Gear').split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase();
const roleNames = {admin:'Administrator', instructor:'Instructor', learner:'Learner'};
const nav = {
 admin: [{id:'overview',label:'Overview',icon:LayoutDashboard},{id:'learners',label:'Learners',icon:Users},{id:'instructors',label:'Instructors',icon:UserRound},{id:'courses',label:'Courses',icon:BookOpen},{id:'slots',label:'Lesson schedule',icon:CalendarDays},{id:'payments',label:'Payments',icon:CreditCard}],
 instructor: [{id:'overview',label:'Overview',icon:LayoutDashboard},{id:'lessons',label:'My lessons',icon:CalendarDays}],
 learner: [{id:'overview',label:'Overview',icon:LayoutDashboard},{id:'available',label:'Book a lesson',icon:CalendarDays},{id:'lessons',label:'My lessons',icon:ClipboardList},{id:'progress',label:'My progress',icon:Activity},{id:'payments',label:'Payments',icon:CreditCard}]
};
async function request(path, token, method='GET', body, requestId) {
 if (isDemo) return (await demo).request(path, method, body, token);
 const response = await fetch(`${API}${path}`, {method, headers:{...(requestId ? {'Idempotency-Key':requestId} : {}),...(token ? {Authorization:`Bearer ${token}`} : {}),...(body !== undefined ? {'Content-Type':'application/json'} : {})}, ...(body !== undefined ? {body:JSON.stringify(body)} : {})});
 if (token && path !== '/api/me/' && [401,403].includes(response.status)) {
   window.dispatchEvent(new CustomEvent('firstgear:denied', {detail: token}));
 }
 const json = response.status === 204 ? null : await response.json().catch(()=>null);
 if (!response.ok) { const e = new Error(Object.keys(json?.errors || {}).length ? Array.isArray(json.errors) ? json.errors.join(' ') : Object.entries(json.errors).map(([k,v])=>`${k}: ${Array.isArray(v)?v.join(', '):typeof v==='object'?JSON.stringify(v):v}`).join(' · ') : json?.message || `Request failed (${response.status})`); e.status=response.status; throw e; }
 if (response.status !== 204 && !json?.success) throw new Error('Unexpected server response. Check the record before trying again.');
 return json?.data;
}
function Logo() {
  return <div className="brand">
    <svg width="40" height="40" viewBox="0 0 40 40" aria-hidden="true">
      <rect width="40" height="40" rx="12" fill="currentColor"/>
      <path fill="#f7f7e9" d="M6 31L16 9H19L13 31ZM34 31L24 9H21L27 31Z"/>
      <path stroke="#ffab64" strokeWidth="2.6" d="M20 11V14M20 17V21M20 25V31"/>
    </svg>
    <span>First Gear</span>
  </div>;
}
function Badge({status}) { return <span className={'badge '+(status || '').toLowerCase()}><span/> {pretty(status)}</span>; }
function Button({children,icon:Icon,variant='primary',...props}) { return <button className={'button '+variant} {...props}>{Icon&&<Icon size={16}/>} {children}</button>; }
function Avatar({name,index=0}) { return <span className={'avatar a'+(index%4)}>{initials(name)}</span>; }
function Empty({title='Nothing here yet',text='When there is something to show, it will appear here.'}) {return <div className="empty"><span><ClipboardList size={22}/></span><strong>{title}</strong><p>{text}</p></div>}
function Modal({title,onClose,children}) {useEffect(()=>{const h=e=>e.key==='Escape'&&onClose();window.addEventListener('keydown',h);return()=>window.removeEventListener('keydown',h)},[onClose]);return <div className="overlay" onMouseDown={e=>e.target===e.currentTarget&&onClose()}><div className="modal" role="dialog" aria-modal="true" aria-label={title}><div className="modal-head"><div><span className="eyebrow">FIRST GEAR WORKSPACE</span><h2>{title}</h2></div><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={20}/></button></div>{children}</div></div>}
function LoginShell({children}) {
  return <main className="login-page">
    <section className="login-left">
      <DriveScene/>
      <Logo/>
      <h1>The road<br/>is <em>yours.</em></h1>
    </section>
    <section className="login-right"><div className="login-form">{children}
      {import.meta.env.DEV && <div className="auth-links"><a href="/demo">Explore with mock data</a></div>}
    </div></section>
  </main>;
}
function CourseBooking({token, refresh, onBooked}) {
 const [selection,setSelection] = useState('');
 const [day,setDay] = useState('');
 const [page,setPage] = useState(1);
 const [retry,setRetry] = useState(0);
 const [pending,setPending] = useState(null);
 const [saving,setSaving] = useState(false);
 const [error,setError] = useState('');
 const revision = refresh + ':' + retry;
 const catalogue = useData('/api/learner/courses/', token, revision);
 const slots = useData(`/api/learner/slots/available/?page_size=5&page=${page}${day?'&date='+day:''}`,token,revision);
 const courses = catalogue.data?.courses || [];
 const current = catalogue.data?.current_course;
 const course = courses.find(item=>item.id===(current || selection)) || courses[0];
 const reload = () => { setPage(1); setRetry(n=>n+1); };
 async function confirmBooking() {
   if (saving || !pending) return;
   setSaving(true);
   setError('');
   try {
     const body = pending.enrol ? {course:pending.course.id,fee:pending.course.fee} : {};
     await request(`/api/learner/slots/${pending.slot.id}/book/`, token, 'POST', body);
     setPending(null);
     setPage(1);
     onBooked(pending.slot);
   } catch (err) {
     setPending(null);
     setError(err.message);
     reload();
   } finally { setSaving(false); }
 }
 return <div className="course-booking">
   <section className="panel">
     <div className="panel-title"><div>
       <span className="eyebrow">COURSE CATALOGUE</span><h2>All courses</h2>
       <p>{current?'Bookings count towards your current course.':'Choose a course for your first lesson.'}</p>
     </div></div>
     {catalogue.loading?<Loading/>:catalogue.error?<ErrorBox message={catalogue.error}/>:
       !courses.length?<Empty title="No courses available" text="Check back when the school adds a course."/>:
       <div className="course-options">{courses.map(item=>{
         const chosen = item.id===course?.id;
         const details = <>
           <span className="course-heading"><strong>{item.name}</strong><b>{money(item.fee)}</b></span>
           <span className="course-facts"><BookOpen size={15}/>{item.total_lessons} {item.total_lessons===1?'lesson':'lessons'} <Clock3 size={15}/>{item.duration} min each</span>
           {item.description && <span className="course-description">{item.description}</span>}
           {chosen && <span className="course-selected"><CheckCircle2 size={15}/>{current?'Enrolled':'Selected'}</span>}
         </>;
         const className='course-option'+(chosen?' selected':'');
         return current ? <div className={className} key={item.id}>{details}</div> :
           <button type="button" className={className} key={item.id} aria-pressed={chosen}
             onClick={()=>{setSelection(item.id);setError('')}}>{details}</button>;
       })}</div>}
   </section>
   <section className="panel booking-times">
     <div className="panel-title"><div>
       <span className="eyebrow">BOOK A LESSON</span><h2>Available slots</h2>
       {course && <p>{course.name}</p>}
     </div>
     <div className="booking-date">
       <input aria-label="Filter available slots by date" className="filter-control" type="date" value={day}
         onChange={event=>{setDay(event.target.value);setPage(1);setError('')}}/>
       {day && <button className="text-button" onClick={()=>{setDay('');setPage(1)}}>All dates</button>}
     </div></div>
     {error && <div role="alert"><ErrorBox message={error}/></div>}
     {slots.loading?<Loading/>:slots.error?<ErrorBox message={slots.error}/>:
       !list(slots.data).length?<Empty title={day?'No slots on this date':'No upcoming slots'} text={day?'Choose another date or show all dates.':'New lesson times will appear here when the school adds them.'}/>:
       list(slots.data).map(slot=><div className="booking-time" key={slot.id}>
         <div><strong>{dateStr(slot.lesson_date)}</strong>
           <span>{time(slot.start_time)} – {time(slot.end_time)}</span>
           <small>{slot.instructor_name}</small></div>
         <Button disabled={!course || catalogue.loading || Boolean(catalogue.error) || saving}
           onClick={()=>{setError('');setPending({slot,course,enrol:!current})}}>Book slot</Button>
       </div>)}
     {!slots.loading && !slots.error && <Pagination data={slots.data} page={page} onPage={setPage} shown={list(slots.data).length}/>}
     <button className="text-button refresh-slots" onClick={()=>{setError('');reload()}}>Refresh availability</button>
   </section>
   {pending && <Modal title={pending.enrol?'Enrol and book a lesson?':'Book this lesson?'} onClose={()=>{if(!saving)setPending(null)}}>
     <div className="modal-body">
       <p className="modal-intro"><strong>{pending.course.name}</strong> with {pending.slot.instructor_name}<br/>
         {dateStr(pending.slot.lesson_date)} · {time(pending.slot.start_time)} – {time(pending.slot.end_time)}</p>
       {pending.enrol && <p className="modal-intro booking-fee">This creates a new enrolment for {pending.course.total_lessons} {pending.course.total_lessons===1?'lesson':'lessons'}. The full course fee of <strong>{money(pending.course.fee)}</strong> will appear in your balance. No payment is taken now. If you already enrolled at the school, ask them to link your record first.</p>}
       <div className="modal-actions">
         <Button disabled={saving} variant="secondary" onClick={()=>setPending(null)}>Cancel</Button>
         <Button disabled={saving} onClick={confirmBooking}>{saving?'Booking…':pending.enrol?'Enrol and book':'Confirm booking'}</Button>
       </div>
     </div>
   </Modal>}
 </div>;
}

function NewAccountOverview({account,refresh,onBooked}) {
 const learner = account.role === 'learner';
 return <>
   <SectionHead eyebrow={roleNames[account.role].toUpperCase()+' / OVERVIEW'}
     title={`Welcome, ${account.name.split(' ')[0]}`} description="Your First Gear account is active."/>
   {learner && <CourseBooking token={account.session.access_token} refresh={refresh} onBooked={onBooked}/>}
   <div className="dashboard-grid">
     <div className="dashboard-main">
       <div className="panel small-summary">
         <span className="eyebrow">YOUR ACCOUNT</span><h2>{account.name}</h2>
         <div className="summary-line"><span>Email</span><b>{account.email}</b></div>
         <div className="summary-line"><span>Role</span><b>{roleNames[account.role]}</b></div>
         <div className="summary-line"><span>Account code</span><b>{account.account_code}</b></div>
       </div>
       <div className="panel schedule-panel">
         <div className="panel-title"><div>
           <span className="eyebrow">SCHOOL RECORDS</span>
           <h2>{learner ? 'Already enrolled at the school?' : 'Your teaching schedule'}</h2>
           <p>Show your account code to the school so they can connect your {learner ? 'enrolment' : 'instructor record'}. Keep your password private.</p>
         </div></div>
         <Button variant="secondary" onClick={()=>window.location.reload()}>Refresh records</Button>
       </div>
     </div>
     <aside className="dashboard-side">
       <div className="welcome-card"><h2>{learner ? 'Ready to drive?' : 'Lesson planner'}</h2><DriveScene/></div>
     </aside>
   </div>
 </>;
}

function App({account,signOut,demoControls}){
 const {role, name:displayName, session} = account;
 const [linked,setLinked]=useState(account.linked!==false);
 const [scheduleFor,setScheduleFor]=useState(null);
 const [page,setCurrentPage]=useState(()=>{
   const [area,id] = location.pathname.split('/').slice(isDemo ? 2 : 1);
   return account.linked!==false && area===role && nav[role].some(x=>x.id===id) ? id : 'overview';
 });
 function setPage(next, instructor=null) {
   setScheduleFor(instructor);
   setCurrentPage(next);
 }
 const [notice,setNotice]=useState(''),[mobile,setMobile]=useState(false),[modal,setModal]=useState(null),[refresh,setRefresh]=useState(0);
 useEffect(()=>{
   const path = role!=='admin' && !session.direct ? '/existing' : `/${role}/${page}`;
   const selection = account.instructorId ? '?instructor='+encodeURIComponent(account.instructorId) : '';
   window.history.replaceState(null,'',isDemo ? '/demo'+path+selection : path);
 },[role,page,account.instructorId]);
 useEffect(()=>{
   if (isDemo || role !== 'instructor') return;
   const reload = () => setRefresh(n => n+1);
   window.addEventListener('focus', reload);
   return () => window.removeEventListener('focus', reload);
 },[role]);
 function showNotice(msg){setNotice(msg);setTimeout(()=>setNotice(''),4000)}
 const token=isDemo ? account.instructorId : session?.access_token;
 async function mutate(path,method,body,requestId){try{await request(path,token,method,body,requestId);setModal(null);setRefresh(x=>x+1);showNotice('Changes saved successfully.');return true}catch(e){showNotice(e.message);return false}}
 function onBooked(slot){
   setLinked(true);
   setRefresh(n=>n+1);
   showNotice(`Lesson booked for ${dateStr(slot.lesson_date)} at ${time(slot.start_time)}.`);
 }
 const items=linked ? nav[role] : nav[role].slice(0,1);
 return <div className="app-shell"><aside className={'sidebar '+(mobile?'open':'')}><div className="side-top"><Logo/><button className="mobile-close icon-btn" aria-label="Close menu" onClick={()=>setMobile(false)}><X size={18}/></button></div><div className="workspace"><span className="workspace-icon"><SteeringWheel size={19}/></span><div><b>First Gear School</b><small>{roleNames[role]} workspace</small></div></div><div className="nav-caption">MAIN MENU</div><nav>{items.map(({id,label,icon:Icon})=><button key={id} aria-current={page===id?"page":undefined} className={'nav-item '+(page===id?'selected':'')} onClick={()=>{setPage(id);setMobile(false)}}><Icon size={18}/><span>{label}</span>{page===id&&<span className="nav-dot"/>}</button>)}</nav><div className="side-bottom"><button className="profile" aria-label="Sign out" title="Sign out" onClick={signOut}><Avatar name={displayName}/><span><b>{displayName}</b><small>{roleNames[role]}</small></span><LogOut size={17}/></button></div></aside>{mobile&&<div className="mobile-shade" onClick={()=>setMobile(false)}/>}<main className="main"><header className="topbar"><button className="icon-btn hamburger" aria-label="Open menu" onClick={()=>setMobile(true)}><Menu size={21}/></button><div className="breadcrumbs">Workspace <ChevronRight size={14}/><b>{items.find(x=>x.id===page)?.label}</b></div>
   <div className="top-actions">{demoControls || <span className="header-date"><Calendar size={15}/> {date.toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}</span>}<span className="top-divider"/><Avatar name={displayName}/></div></header>
   <div className="content" key={page}>{!linked?<NewAccountOverview account={account} refresh={refresh} onBooked={onBooked}/>:page==='overview'?<Overview role={role} token={token} refresh={refresh} setPage={setPage} setModal={setModal} name={displayName} onBooked={onBooked}/>:<Section scheduleFor={scheduleFor} setPage={setPage} role={role} page={page} token={token} refresh={refresh} setModal={setModal} mutate={mutate}/>}</div><footer className="footer"><span>© {date.getFullYear()} First Gear. Made for the road ahead.</span><span>DRIVE WITH CONFIDENCE <span>✳</span></span></footer></main>{notice&&<div className="toast">{notice}</div>}{modal&&<ActionModal {...modal} onClose={()=>setModal(null)} mutate={mutate} role={role} token={token}/>}</div>
}
function useData(path,token,refresh){const [data,setData]=useState(null),[loading,setLoading]=useState(true),[error,setError]=useState('');useEffect(()=>{let alive=true;setLoading(true);setError('');request(path,token).then(d=>{if(alive)setData(d)}).catch(e=>{if(alive)setError(e.message)}).finally(()=>{if(alive)setLoading(false)});return()=>{alive=false}},[path,token,refresh]);return {data,loading,error}}
const list = x => Array.isArray(x)?x:x?.results||[];
function Loading(){return <div className="loading"><LoaderCircle className="spin" size={19}/> Loading your workspace…</div>}
function ErrorBox({message}){return <div className="error-box">{message}</div>}
function Metric({label,value,icon:Icon,detail,tone='green'}){return <div className="metric"><div className="metric-top"><span>{label}</span><span className={'metric-icon '+tone}><Icon size={18}/></span></div><strong>{value ?? '—'}</strong><div className="metric-detail"><span className="mini-dot"/> {detail}</div></div>}
function SectionHead({eyebrow,title,description,action}){return <div className="section-heading"><div><span className="eyebrow">{eyebrow}</span><h1>{title}<span className="heading-dot">.</span></h1><p>{description}</p></div>{action}</div>}
function InstructorRoster({learners=[]}) {
  const [search,setSearch] = useState('');
  const [page,setPage] = useState(1);
  const size = 5;
  const nextTime = l => l.next_lesson ? l.next_lesson.lesson_date + l.next_lesson.start_time : 'z';
  const matches = learners.filter(l => l.name.toLowerCase().includes(search.trim().toLowerCase()))
    .sort((a,b) => nextTime(a).localeCompare(nextTime(b)) || a.name.localeCompare(b.name));
  const current = Math.min(page, Math.ceil(matches.length/size) || 1);
  const rows = matches.slice((current-1)*size, current*size);
  return <section className="panel instructor-roster">
    <div className="panel-title">
      <div><h2>My learners</h2><p>Assigned learners and upcoming bookings</p></div>
      <div className="search-box"><Search size={16}/>
        <input type="search" placeholder="Find a learner" aria-label="Find a learner"
          value={search} onChange={e=>{setSearch(e.target.value);setPage(1)}}/>
      </div>
    </div>
    {rows.length ? rows.map(({id,name,course_name,assigned,next_lesson:slot},i)=>
      <div className="roster-row" key={id}>
        <Avatar name={name} index={i}/>
        <div><b>{name}</b><small>{course_name} · {assigned?'Assigned':'Lesson only'}</small></div>
        <div>{slot ? <><b>{dateStr(slot.lesson_date)}</b><small>{time(slot.start_time)} – {time(slot.end_time)}</small></> : 'No upcoming lesson'}</div>
      </div>
    ) : <p>{search ? 'No matching learners.' : 'No assignments or upcoming bookings yet.'}</p>}
    <Pagination data={{count:matches.length,previous:current>1,next:current*size<matches.length}}
      page={current} onPage={setPage} shown={rows.length}/>
  </section>;
}
function Overview({role,token,refresh,setPage,setModal,name,onBooked}){
 const {data:d,loading,error}=useData(`/api/${role}/dashboard/`,token,refresh);
 const lp=role==='admin'?'/api/admin/slots/?date='+today():
   role==='instructor'?'/api/instructor/lessons/?date='+today():`/api/${role}/lessons/`;
 const lessons=useData(lp,token,refresh);
 if(loading)return <Loading/>;if(error)return <ErrorBox message={error}/>;
 const metrics=role==='admin'?[['Total learners',d.total_learners,Users,'All registered learners','green'],['Active instructors',d.active_instructors,UserRound,'Ready to teach','peach'],["Today's lessons",d.todays_lessons,CalendarDays,'Booked for today','blue'],['Outstanding fees',money(d.outstanding_fees),CircleDollarSign,'Across all learners','yellow']]:role==='instructor'?[["Today's lessons",d.todays_lessons,CalendarDays,'Booked for today','green'],['Upcoming lessons',d.upcoming_lessons,Clock3,'On your schedule','peach'],['Completed lessons',d.completed_lessons,CheckCircle2,'Lessons completed','blue'],['Assigned learners',d.total_assigned_learners,Users,'Learning with you','yellow']]:[['Lessons completed',d.completed_lessons,CheckCircle2,`Out of ${d.total_lessons} lessons`,'green'],['Lessons remaining',d.remaining_lessons,SteeringWheel,'Keep up the momentum','peach'],['Upcoming lessons',d.upcoming_lessons,CalendarDays,'On your schedule','blue'],['Outstanding balance',money(d.outstanding_balance),CircleDollarSign,'Course fee remaining','yellow']];
 const firstName=(role==='instructor'?d.instructor_name:role==='learner'?d.learner_name:name)?.split(' ')[0]||'there';
 return <><SectionHead eyebrow="YOUR WORKSPACE / OVERVIEW" title={`Good ${date.getHours()<12?'morning':date.getHours()<17?'afternoon':'evening'}, ${pretty(firstName)}`} description="Here is your overview for today." action={<div className="date-chip"><Calendar size={16}/>{date.toLocaleDateString('en-IN',{weekday:'long',day:'numeric',month:'long'})}</div>}/><div className="metrics">{metrics.map(([l,v,i,detail,tone])=><Metric key={l} label={l} value={v} icon={i} detail={detail} tone={tone}/>)}</div>{role==='learner'&&<CourseBooking token={token} refresh={refresh} onBooked={onBooked}/>}<div className="dashboard-grid"><div className="dashboard-main">
   {role==='instructor' && <InstructorRoster learners={d.learners}/>}
   <div className="panel schedule-panel"><div className="panel-title"><div><span className="eyebrow">THE ROAD AHEAD</span><h2>{role==='learner'?'Your lessons':"Today's schedule" }</h2><p>Lesson times and booking status.</p></div><button className="text-button" onClick={()=>setPage(role==='admin'?'slots':'lessons')}>View all <ArrowRight size={15}/></button></div>{lessons.loading?<Loading/>:lessons.error?<ErrorBox message={lessons.error}/>:<LessonRows rows={role==='instructor' ? list(lessons.data) : list(lessons.data).slice(0,4)} role={role} setModal={setModal}/>}</div><div className="bottom-panels"><div className="panel insight">
   <span className="eyebrow">{role==='admin'?'TOTAL REVENUE':role==='learner'?'COURSE PROGRESS':'COMPLETED LESSONS'}</span>
   <h2>{role==='admin'?money(d.total_revenue):role==='learner'?`${d.completed_lessons} / ${d.total_lessons} lessons`:d.completed_lessons}</h2>
   {role==='learner' && <progress value={d.completed_lessons} max={d.total_lessons} aria-label="Course progress"/>}
   <button className="inline-link" onClick={()=>setPage(role==='learner'?'progress':role==='instructor'?'lessons':'payments')}>
     {role==='learner'?'See your progress':role==='instructor'?'View my lessons':'View payments'} <ArrowRight size={15}/>
   </button>
 </div><div className="panel small-summary"><span className="eyebrow">AT A GLANCE</span><h2>{role==='learner'?'Your course':'Your school'}</h2><div className="summary-line"><span>{role==='learner'?'Course': 'Completed lessons'}</span><b>{role==='learner'?d.course_name:d.completed_lessons}</b></div><div className="summary-line"><span>{role==='learner'?'Amount paid':role==='admin'?'Active learners':'Upcoming lessons'}</span><b>{role==='learner'?money(d.total_paid):role==='admin'?d.active_learners:d.upcoming_lessons}</b></div><div className="summary-line"><span>{role==='learner'?'Course fee':role==='admin'?'Courses':'Assigned learners'}</span><b>{role==='learner'?money(d.course_fee):role==='admin'?d.total_courses:d.total_assigned_learners}</b></div></div></div></div><aside className="dashboard-side"><div className="welcome-card">
   <h2>{role==='learner'?'Ready to drive?':"Lesson planner"}</h2>
   <button onClick={()=>setPage(role==='admin'?'slots':role==='instructor'?'lessons':'available')}>
     {role==='learner'?'Book a lesson':'View schedule'} <ArrowRight size={16}/>
   </button>
   <DriveScene/>
 </div><div className="panel quick-panel"><span className="eyebrow">KEEP THINGS MOVING</span><h2>Quick actions</h2>{(role==='admin'?[['Manage learners','learners',Users],['View lesson schedule','slots',CalendarDays],['See payments','payments',CreditCard]]:role==='instructor'?[['View my lessons','lessons',CalendarDays]]:[['Find a lesson','available',CalendarDays],['View my progress','progress',Activity],['See payments','payments',CreditCard]]).map(([label,p,Icon])=><button key={p} onClick={()=>setPage(p)}><span className="quick-icon"><Icon size={16}/></span><span>{label}</span><ChevronRight size={16}/></button>)}</div></aside></div></>
}
function LessonRows({rows,role,setModal}) {if(!rows.length)return <Empty title="No lessons to show" text="Your lessons will appear here when they’re scheduled."/>;return <div className="lesson-rows">{rows.map((x,i)=><div className="lesson-row" key={x.id}><div className="lesson-time"><strong>{time(x.start_time)}</strong><small>{time(x.end_time)}</small></div><div className={'lesson-indicator c'+i%4}/><Avatar name={role==='learner'?x.instructor_name:x.learner_name||x.instructor_name||'Available'} index={i}/><div className="lesson-person"><strong>{role==='learner'?x.instructor_name:x.learner_name||'Available slot'}</strong><small>{role==='learner'?dateStr(x.lesson_date):(x.course_name||x.instructor_name||dateStr(x.lesson_date))}</small>
  {role==='instructor' && x.insight && <InsightButton lesson={x} setModal={setModal}/>}
  </div><Badge status={x.status}/></div>)}</div>}
const configs={
 learners:{title:'Learners',desc:'Manage enrolments and account access.',singular:'learner',icon:Users},instructors:{title:'Instructors',desc:'Meet the people guiding every journey.',singular:'instructor',icon:UserRound},courses:{title:'Courses',desc:'All your learning journeys, in one place.',singular:'course',icon:BookOpen},slots:{title:'Lesson schedule',desc:'Create time slots and assign learners.',singular:'slot',icon:CalendarDays},payments:{title:'Payments',desc:'Review payments and outstanding fees.',singular:'payment',icon:CreditCard},lessons:{title:'My lessons',desc:'View your schedule and lesson history.',icon:CalendarDays},available:{title:'Find a lesson',desc:'Choose an instructor and an available time.',icon:CalendarDays},progress:{title:'My progress',desc:'A look at how far you’ve come.',icon:Activity}
};
function Pagination({data, page, onPage, shown}) {
  if (!data?.previous && !data?.next) return null;
  return <div className="pagination">
    <span>Showing {shown} of {data.count} results</span>
    <div>
      <button disabled={!data.previous} onClick={()=>onPage(page-1)}><ChevronLeft size={16}/> Previous</button>
      <span>Page {page}</span>
      <button disabled={!data.next} onClick={()=>onPage(page+1)}>Next <ChevronRight size={16}/></button>
    </div>
  </div>;
}

function Section({role,page,token,refresh,setModal,mutate,scheduleFor,setPage}){
 const [filter,setFilter]=useState(''),[query,setQuery]=useState(''),[pageNo,setPageNo]=useState(1);
 const [day,setDay]=useState('');
 let endpoint=role==='admin'?`/api/admin/${page}/`:page==='available'?'/api/learner/slots/available/':`/api/${role}/${page}/`;
 const params=new URLSearchParams();
 if(day) params.set('date',day);
 if(filter) params.set('status',filter);
 if(page==='slots' && scheduleFor) params.set('instructor',scheduleFor.id);
 if(query && role==='admin' && page==='learners') params.set('search',query);
 if(pageNo>1) params.set('page',pageNo);
 if(params.toString()) endpoint+='?'+params;
 const {data,loading,error}=useData(endpoint,token,refresh);
 const cfg=configs[page]; const canAdd=role==='admin'&&['learners','instructors','courses','slots','payments'].includes(page);
 const action=canAdd?<Button icon={Plus} onClick={()=>setModal({kind:'form',entity:page,
   defaults:page==='slots'?{instructor:scheduleFor?.id,lesson_date:day || undefined}:{}})}>Add {cfg.singular}</Button>:null;
 function filterChange(e){setFilter(e.target.value);setPageNo(1)}
 function accountAction(x) {
   if (isDemo || !['learners','instructors'].includes(page)) return null;
   const path = `/api/admin/${page}/${x.id}/account/`;
   const passwordAction = x.is_active && x.email && x.has_password &&
     <button onClick={()=>setModal({kind:'password',record:x,path})}>{x.has_password?'Reset password':'Set password'}</button>;
   if (x.user_id) return <>{passwordAction}<button onClick={()=>setModal({kind:'confirm', title:`Unlink ${x.name}?`,
     text:'This removes access to the school record. Their account and the school record will be kept.',
     path:path+'?user='+x.user_id,method:'DELETE'})}>Unlink account</button></>;
   if (!x.is_active) return null;
   if (!x.email) return <button onClick={()=>setModal({kind:'form',entity:page,record:x})}>Add email</button>;
   return <><button onClick={()=>setModal({kind:'linkRegistration',record:x,path})}>Link registration</button>
     <button onClick={()=>setModal({kind:'confirm',title:`Link ${x.name}?`,
     text:`Grant the verified account ${x.email} access to this ${configs[page].singular} record. Check the email before continuing.`,
     path,method:'POST',body:{email:x.email}})}>Link Supabase account</button></>;
 }
 const adminAction=x=> <div className="row-actions">
   {page==='instructors' && <button onClick={()=>setPage('slots',x)}>View schedule</button>}
   {accountAction(x)}{page!=='payments'&&(page!=='slots'||x.status==='available')&&<button onClick={()=>setModal({kind:'form',entity:page,record:x})}>Edit</button>}{page==='learners'&&<button onClick={()=>setModal({kind:'history',record:x})}>History</button>}{page==='slots'&&x.status==='available'&&<button onClick={()=>setModal({kind:'assign',record:x})}>Assign</button>}{page==='slots'&&x.status==='booked'&&<button onClick={()=>setModal({kind:'confirm',title:'Complete this lesson?',text:'Confirm that the scheduled lesson has ended. This cannot be undone.',path:`/api/admin/slots/${x.id}/complete/`,method:'PATCH',body:{}})}>Complete</button>}{page==='slots'&&['booked','available'].includes(x.status)&&<button onClick={()=>setModal({kind:'confirm',title:'Cancel this lesson?',text:'This will mark the lesson as cancelled.',path:`/api/admin/slots/${x.id}/cancel/`,method:'POST',body:{}})}>Cancel</button>}{page==='slots'&&!x.learner&&['available','cancelled'].includes(x.status)&&<button onClick={()=>setModal({kind:'confirm',title:'Delete this slot?',text:'This unbooked slot will be removed.',path:`/api/admin/slots/${x.id}/`,method:'DELETE'})}>Delete</button>}{['learners','instructors','courses'].includes(page)&&!x.is_active&&<button onClick={()=>mutate(`/api/admin/${page}/${x.id}/`,'PATCH',{is_active:true})}>Reactivate</button>}{['learners','instructors','courses'].includes(page)&&x.is_active&&<button onClick={()=>setModal({kind:'confirm',title:`Deactivate ${x.name}?`,text:'This record will remain in your history.',path:`/api/admin/${page}/${x.id}/`,method:'DELETE'})}>Deactivate</button>}</div>;
 let rows=page==='payments'&&role==='learner'?data?.payments:list(data);
 return <><SectionHead eyebrow={`YOUR WORKSPACE / ${cfg.title.toUpperCase()}`} title={cfg.title} description={cfg.desc} action={action}/>{page==='progress'&&!loading&&!error?<><div className="metrics progress-metrics"><Metric label="Total lessons" value={data.total_lessons} icon={BookOpen} detail="Your course plan"/><Metric label="Completed" value={data.completed_lessons} icon={CheckCircle2} detail="Every step counts" tone="peach"/><Metric label="Remaining" value={data.remaining_lessons} icon={SteeringWheel} detail="The road ahead" tone="blue"/></div><div className="panel big-panel"><div className="panel-title"><div><span className="eyebrow">WORDS FROM YOUR INSTRUCTOR</span><h2>Your progress notes</h2><p>A record of the little wins along the way.</p></div></div>{data.notes?.length?<div className="notes-list">{data.notes.map(x=><div className="note-card" key={x.id}><span className="note-icon"><BookOpen size={18}/></span><div><strong>{x.instructor_name}</strong><small>{dateStr(x.lesson_date)}</small><p>{x.progress_note}</p></div></div>)}</div>:<Empty title="No notes yet" text="Your instructor’s notes will show up here."/>}<Pagination data={data} page={pageNo} onPage={setPageNo} shown={data.notes?.length}/></div></>:<div className="panel big-panel"><div className="table-heading"><div><span className="eyebrow">{page==='available'?'YOUR NEXT STEP':'ALL IN ONE PLACE'}</span><h2>{page==='available'?'Available slots':page==='lessons'?'Your lessons':cfg.title}</h2><p>{page==='available'?'Choose a time that suits you.':''}</p></div><div className="filter-group">{role==='admin'&&page==='learners'&&<div className="search-box"><Search size={16}/><input aria-label="Search learners" placeholder="Search learners..." value={query} onChange={e=>{setQuery(e.target.value);setPageNo(1)}}/></div>}
   {page==='slots' && scheduleFor && <button className="text-button" aria-label="Clear instructor filter" onClick={()=>{setPage('slots');setPageNo(1)}}>{scheduleFor.name} <X size={15}/></button>}
   {(page==='available' || page==='slots' || role==='instructor') &&
     <input aria-label="Filter by date" className="filter-control" type="date" value={day} onChange={e=>{setDay(e.target.value);setPageNo(1)}}/>}
   {(page==='lessons'||page==='slots')&&<select className="filter-control" aria-label="Filter by status" value={filter} onChange={filterChange}><option value="">All statuses</option>{['available','booked','completed','cancelled'].map(s=><option key={s} value={s}>{pretty(s)}</option>)}</select>}</div></div>{loading?<Loading/>:error?<ErrorBox message={error}/>:<>{role==='learner'&&page==='payments'&&<div className="finance-strip"><div><small>COURSE FEE</small><b>{money(data.course_fee)}</b></div><div><small>TOTAL PAID</small><b>{money(data.total_paid)}</b></div><div><small>OUTSTANDING BALANCE</small><b>{money(data.outstanding_balance)}</b></div></div>}{rows?.length?<div className="table-wrap"><table><thead><tr>{(page==='learners'?['Learner','Phone','Course','Instructor','Balance','Status','']:page==='instructors'?['Instructor','Phone','Email','Status','']:page==='courses'?['Course','Fee','Duration','Lessons','Status','']:page==='payments'?role==='admin'?['Learner','Date','Method','Amount']:['Date','Method','Notes','Amount']:page==='available'?['Instructor','Date','Time','']:role==='instructor'?['Learner','Insights','Date','Time','Status','']:['Instructor / learner','Date','Time','Status','']).map((h,i)=><th key={i}>{h}</th>)}</tr></thead><tbody>{rows.map((x,i)=><tr key={x.id}>{page==='learners'?<><td><Person name={x.name} index={i}/></td><td>{x.phone}</td><td>{x.course_name}</td><td>{x.instructor_name||'—'}</td><td>{money(x.balance)}</td><td><Badge status={x.is_active?'active':'inactive'}/></td><td>{adminAction(x)}</td></>:page==='instructors'?<><td><Person name={x.name} index={i}/></td><td>{x.phone}</td><td>{x.email||'—'}</td><td><Badge status={x.is_active?'active':'inactive'}/></td><td>{adminAction(x)}</td></>:page==='courses'?<><td><b>{x.name}</b></td><td>{money(x.fee)}</td><td>{x.duration} min</td><td>{x.total_lessons}</td><td><Badge status={x.is_active?'active':'inactive'}/></td><td>{adminAction(x)}</td></>:page==='payments'?<>{role==='admin'&&<td><Person name={x.learner_name||x.learner||'Learner'} index={i}/></td>}<td>{dateStr(x.payment_date)}</td><td>{pretty(x.payment_method)}</td>{role==='learner'&&<td>{x.notes||'—'}</td>}<td><b>{money(x.amount)}</b></td></>:<><td><Person name={role==='instructor'?x.learner_name||'Available slot':page==='slots'?x.learner_name||x.instructor_name||'Available slot':x.instructor_name} index={i}/>{page==='slots' && x.learner_name && <small className="slot-instructor">{x.instructor_name}</small>}</td>
  {role==='instructor' && <td className="insight-cell"><InsightButton lesson={x} setModal={setModal}/></td>}
  <td>{dateStr(x.lesson_date)}</td><td>{time(x.start_time)} – {time(x.end_time)}</td>{page!=='available'&&<td><Badge status={x.status}/></td>}<td>{role==='admin'?adminAction(x):<div className="row-actions">{page==='available'?<button onClick={()=>setModal({kind:'confirm',title:'Book this lesson?',text:`${dateStr(x.lesson_date)} at ${time(x.start_time)} with ${x.instructor_name}.`,path:`/api/learner/slots/${x.id}/book/`,method:'POST',body:{}})}>Book lesson</button>:role==='learner'?<>{x.progress_note&&<button onClick={()=>setModal({kind:'noteView',record:x})}>View note</button>}{x.status==='booked'&&<button onClick={()=>setModal({kind:'confirm',title:'Cancel this booking?',text:'Only future lessons can be cancelled.',path:`/api/learner/slots/${x.id}/cancel/`,method:'POST',body:{}})}>Cancel</button>}</>:<><button onClick={()=>setModal({kind:'lesson',record:x})}>Details</button>{x.status==='booked'&&<button onClick={()=>setModal({kind:'confirm',title:'Complete this lesson?',text:'This will mark the booked lesson as completed.',path:`/api/instructor/lessons/${x.id}/complete/`,method:'PATCH',body:{}})}>Complete</button>}{x.learner_name && ['booked','completed'].includes(x.status) && <button onClick={()=>setModal({kind:'progress',record:x})}>Progress note</button>}</>}</div>}</td></>}</tr>)}</tbody></table></div>:<Empty/>}<Pagination data={data} shown={rows?.length} page={pageNo} onPage={setPageNo}/></>}</div>}</>
}
function InsightButton({lesson, setModal}) {
  if (!lesson.learner_name || !['booked','completed'].includes(lesson.status)) return null;
  return <button type="button" className="insight-button"
    aria-label={`${lesson.insight ? 'Edit' : 'Add'} insight for ${lesson.learner_name}`}
    onClick={()=>setModal({kind:'insight',record:lesson})}>
    {lesson.insight && <span>{lesson.insight}</span>}
    <b>{lesson.insight ? 'Edit' : 'Add insight'}</b>
  </button>;
}

function Person({name,index}){return <div className="person"><Avatar name={name} index={index}/><b>{name}</b></div>}
const forms={
 learners:[['name','Full name','text',true],['phone','Phone number','text',true],['email','Email address','email'],['address','Address','text',true],['course','Course','select-course',true],['instructor','Instructor','select-instructor'],['joined_date','Joined date','date',true]],
 instructors:[['name','Full name','text',true],['phone','Phone number','text',true],['email','Email address','email']],
 courses:[['name','Course name','text',true],['description','Description','text'],['fee','Course fee (₹)','number',true],['duration','Duration per lesson (minutes)','number',true],['total_lessons','Total lessons','number',true]],
 slots:[['instructor','Instructor','select-instructor',true],['learner','Learner (optional)','select-learner'],['lesson_date','Lesson date','date',true],['start_time','Start time','time',true],['end_time','End time','time',true]],
 payments:[['learner','Learner','select-learner',true],['amount','Amount (₹)','number',true],['payment_date','Payment date','date',true],['payment_method','Payment method','payment-method',true],['notes','Notes','text']]
};
async function getOptions(path,token){let url=path,all=[];while(url){const data=await request(url,token);all.push(...list(data));url=data?.next?new URL(data.next).pathname+new URL(data.next).search:null}return all}
function LessonLearnerSelect({learners, instructor, value, onChange, required=false}) {
  const active = learners?.filter(l=>l.is_active).sort((a,b)=>a.name.localeCompare(b.name)) || [];
  const assigned = l => instructor && l.instructor === instructor;
  const choices = rows => rows.map(l=><option key={l.id} value={l.id}>
    {l.name} · {l.course_name}{l.phone ? ' · '+l.phone.slice(-4) : ''}
  </option>);
  return <select required={required} value={value || ''} onChange={e=>onChange(e.target.value)}>
    <option value="">{!learners?'Loading learners…':required?'Select a learner':'Leave slot available'}</option>
    {active.some(assigned) ? <>
      <optgroup label="Assigned to this instructor">{choices(active.filter(assigned))}</optgroup>
      <optgroup label="Other learners">{choices(active.filter(l=>!assigned(l)))}</optgroup>
    </> : choices(active)}
  </select>;
}
function ActionModal({kind,entity,record,defaults,title,text,path,method,body,onClose,mutate,token}){
 // Keep the same reference if the response is lost and the user retries.
 const [paymentId] = useState(() => entity === 'payments' ? crypto.randomUUID() : undefined);
 const [historyPage,setHistoryPage] = useState(1);
 const [values,setValues]=useState(()=>({...defaults,...record,joined_date:record?.joined_date||today(),payment_date:today(),payment_method:'upi',progress_note:record?.progress_note||''})),[options,setOptions]=useState({}),[loading,setLoading]=useState(false),[error,setError]=useState(''),[history,setHistory]=useState(null);
 const selectedInstructor = options.instructor?.find(i=>i.id===values.instructor);
 const learnerSelect = <LessonLearnerSelect learners={options.learner} instructor={values.instructor}
   value={values.learner} required={kind==='assign'} onChange={learner=>{
     const primary = options.learner?.find(l=>l.id===learner)?.instructor;
     const instructor = values.instructor || options.instructor?.find(i=>i.id===primary && i.is_active)?.id;
     setValues({...values,learner,instructor});
   }}/>;
 useEffect(()=>{if(kind==='form'||kind==='assign'){const needed=kind==='assign'?['learner']:[...new Set((forms[entity]||[]).filter(f=>f[2].startsWith('select-')).map(f=>f[2].slice(7)))];Promise.all(needed.map(async x=>[x,await getOptions(`/api/admin/${x==='course'?'courses':x==='instructor'?'instructors':'learners'}/`,token)])).then(entries=>setOptions(Object.fromEntries(entries))).catch(e=>setError(e.message))}},[]);
 useEffect(()=>{
   if(kind!=='history') return;
   let active=true;
   setHistory(null);
   setError('');
   request(`/api/admin/learners/${record.id}/payments/?page=${historyPage}`,token)
     .then(data=>{if(active)setHistory(data)})
     .catch(e=>{if(active)setError(e.message)});
   return ()=>{active=false};
 },[kind,record?.id,token,historyPage]);
 async function submit(e){e.preventDefault();setLoading(true);if(kind==='confirm')await mutate(path,method,body);if(kind==='insight'){
   await mutate(`/api/instructor/lessons/${record.id}/insight/`, 'PATCH', {insight:values.insight || ''});
 }
 if(kind==='progress')await mutate(`/api/instructor/lessons/${record.id}/progress/`,'PATCH',{progress_note:values.progress_note});if(kind==='assign')await mutate(`/api/admin/slots/${record.id}/assign-learner/`,'POST',{learner:values.learner});if(kind==='form'){const payload={};forms[entity].forEach(([key,,type])=>{if(values[key]!==undefined&&values[key]!=='' || key==='instructor'&&entity==='learners')payload[key]=values[key]===''?null:values[key]});await mutate(`/api/admin/${entity}/${record?record.id+'/':''}`,record?'PATCH':'POST',payload,paymentId)}setLoading(false)}
 if(kind==='linkRegistration') return <Modal title="Link registration" onClose={onClose}>
   <form autoComplete="off" className="modal-body" onSubmit={async event=>{
     event.preventDefault();
     if(loading) return;
     const code=new FormData(event.currentTarget).get('account_code').trim();
     setLoading(true);
     const ok=await mutate(path,'POST',{email:record.email,account_code:code});
     if(!ok) setError('Check the account code, role and email.');
     setLoading(false);
   }}>
     <p className="modal-intro">Verify that the person showing you the code is {record.name} before granting access to the record for {record.email}.</p>
     <label>Account code<input name="account_code" autoFocus required pattern="[0-9a-fA-F]{12}" placeholder="12 characters from their overview"/></label>
     {error&&<ErrorBox message={error}/>}
     <div className="modal-actions">
       <Button type="button" variant="secondary" disabled={loading} onClick={onClose}>Cancel</Button>
       <Button type="submit" disabled={loading}>Link registration</Button>
     </div>
   </form>
 </Modal>;
 if(kind==='password') return <Modal title={record.has_password?'Reset password':'Set password'} onClose={onClose}>
   <form autoComplete="off" className="modal-body" onSubmit={async event=>{
     event.preventDefault();
     if(loading) return;
     const form=new FormData(event.currentTarget);
     const password=form.get('password');
     if(password!==form.get('repeat')) return setError('The passwords do not match.');
     setLoading(true);
     setError('');
     const ok=await mutate(path,'PATCH',{email:record.email,user_id:record.user_id,password});
     if(!ok) setError('Password was not saved. Check the account details and try again.');
     setLoading(false);
   }}>
     <p className="modal-intro">{record.name} can sign in with {record.email} and this password. No email confirmation is needed.</p>
     <label>New password<input name="password" type="password" autoComplete="new-password" required minLength={12} maxLength={256} placeholder="At least 12 characters"/></label>
     <label>Confirm password<input name="repeat" type="password" autoComplete="new-password" required minLength={12} maxLength={256}/></label>
     {error&&<ErrorBox message={error}/>}
     <div className="modal-actions">
       <Button type="button" variant="secondary" disabled={loading} onClick={onClose}>Cancel</Button>
       <Button type="submit" disabled={loading}>{loading?'Saving…':'Save password'}</Button>
     </div>
   </form>
 </Modal>;
 if(kind==='insight') return <Modal title="Learner insights" onClose={onClose}>
   <form onSubmit={submit} className="modal-body insight-editor">
     <label>What should {record.learner_name} practise next?
       <textarea autoFocus rows={5} maxLength={1000} value={values.insight || ''}
         onChange={e=>setValues({...values,insight:e.target.value})}
         placeholder="Practise clutch control on hill starts. Release the clutch more slowly."/>
     </label>
     <p className="modal-intro">Only you can see this. It appears on your other lessons with this learner.</p>
     <div className="modal-actions">
       <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
       <Button type="submit" disabled={loading || (values.insight || '').trim()===(record.insight || '')}>
         {loading?'Saving...':values.insight?.trim() || !record.insight?'Save insight':'Clear insight'}
       </Button>
     </div>
   </form>
 </Modal>;
 const heading=kind==='form'?`${record?'Edit':'Add'} ${configs[entity].singular}`:kind==='assign'?'Assign a learner':kind==='progress'?'Progress note':kind==='history'?`${record.name}’s payments`:kind==='lesson'?'Lesson details':kind==='noteView'?'Instructor note':title;
 return <Modal title={heading} onClose={onClose}>{kind==='history'?<div className="modal-body">{error&&<ErrorBox message={error}/>} {!history&&!error?<Loading/>:history&&<><div className="finance-strip"><div><small>TOTAL PAID</small><b>{money(history.total_paid)}</b></div><div><small>BALANCE</small><b>{money(history.balance)}</b></div></div>{list(history.payments).map(x=><div className="summary-line" key={x.id}><span>{dateStr(x.payment_date)} · {pretty(x.payment_method)}</span><b>{money(x.amount)}</b></div>)}<Pagination data={history.payments} shown={history.payments.results.length} page={historyPage} onPage={setHistoryPage}/></>}</div>:kind==='lesson'?<div className="modal-body"><div className="detail-list">{[['Learner',record.learner_name||'—'],['Phone',record.learner_phone||'—'],['Course',record.course_name||'—'],['Date',dateStr(record.lesson_date)],['Time',`${time(record.start_time)} – ${time(record.end_time)}`],['Status',pretty(record.status)],['Progress note',record.progress_note||'No note yet']].map(([k,v])=><div className="summary-line" key={k}><span>{k}</span><b>{v}</b></div>)}</div></div>:kind==='noteView'?<div className="modal-body"><p>{record.progress_note}</p><small>{dateStr(record.lesson_date)} · {record.instructor_name}</small></div>:<form onSubmit={submit} className="modal-body">{kind==='confirm'&&<p className="modal-intro">{text}</p>}{kind==='progress'&&<label>Progress note (visible to the learner)<textarea required value={values.progress_note} onChange={e=>setValues({...values,progress_note:e.target.value})} placeholder="Add a note about the lesson..." rows="5"/></label>}{kind==='assign'&&<label>Learner{learnerSelect}</label>}{kind==='form'&&<div className="form-grid">{forms[entity].map(([key,label,type,required])=><label key={key}>{label}{entity==='slots' && key==='learner' ? learnerSelect : type.startsWith('select-')?<select required={required} value={values[key]||''} onChange={e=>setValues({...values,[key]:e.target.value})}><option value="">Select {type.slice(7)}</option>{options[type.slice(7)]?.filter(x=>x.is_active!==false).map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select>:type==='payment-method'?<select value={values[key]} onChange={e=>setValues({...values,[key]:e.target.value})}>{['cash','upi','card'].map(x=><option key={x} value={x}>{pretty(x)}</option>)}</select>:<input readOnly={key==='email'&&Boolean(record?.user_id)} title={key==='email'&&record?.user_id?'Unlink the account to change this email':undefined} required={required} type={type} step={type==='number'?'any':undefined} value={values[key]??''} onChange={e=>setValues({...values,[key]:e.target.value})}/>}</label>)}</div>}
   {entity==='slots' && <div className="booking-hint">
     <p>{values.learner?'Saving books this lesson for the selected learner.':'Choose a learner to book now or leave the slot available.'}</p>
     {!isDemo && selectedInstructor && !selectedInstructor.user_id &&
       <p role="status">{selectedInstructor.name} has no linked account. Link their registration under Instructors so they can see the schedule.</p>}
   </div>}
   {error&&<ErrorBox message={error}/>}<div className="modal-actions"><Button type="button" variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" disabled={loading}>{loading?'Saving…':kind==='confirm'?'Yes, continue':'Save changes'}</Button></div></form>}</Modal>
}

function DemoWorkspace({profiles,instructors}) {
  const initial = location.pathname.split('/')[2];
  const [role, setRole] = useState(Object.hasOwn(profiles, initial) ? initial : 'admin');
  const [selected, setSelected] = useState(() => new URLSearchParams(location.search).get('instructor'));
  const instructor = instructors.find(person => person.id === selected) || profiles.instructor;
  const instructorId = role === 'instructor' ? instructor.id : undefined;
  const controls = <div className="demo-controls">
    <span>Mock data <small>Reload to reset</small></span>
    <select aria-label="Demo role" value={role} onChange={e => setRole(e.target.value)}>
      {Object.entries(roleNames).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
    </select>
    {role === 'instructor' && <select aria-label="Demo instructor" value={instructorId} onChange={e => setSelected(e.target.value)}>
      {instructors.map(person => <option key={person.id} value={person.id}>{person.name}</option>)}
    </select>}
  </div>;
  const profile = role === 'instructor' ? instructor : profiles[role];
  return <App key={instructorId || role} account={{role, name:profile.name, instructorId, session:{direct:true}}}
    demoControls={controls} signOut={() => location.assign('/')}/>;
}

const root = createRoot(document.getElementById('root'));
if (isDemo) {
  demo.then(({profiles,instructors}) => root.render(<DemoWorkspace profiles={profiles} instructors={instructors}/>));
} else {
  import('./Auth').then(({AuthGate}) => root.render(<AuthGate request={request} Shell={LoginShell}>
    {(account, signOut) => <App key={(account.session.user?.id || 'school') + account.role} account={account} signOut={signOut}/>}
  </AuthGate>));
}

