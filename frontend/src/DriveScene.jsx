import React from 'react';
import './scene.css';

function Wheel({x}) {
  return <g transform={`translate(${x} 119)`}>
    <circle r="34" fill="#14292b"/>
    <circle r="26" fill="#0c2021"/>
    <circle r="22" fill="#dbded2"/>
    <g className="spokes">
      {Array.from({length: 8}, (_, i) =>
        <path key={i} transform={`rotate(${i * 45})`} d="M-6-17 Q0-20 6-17 L2-8H-2Z" fill="#384d4e"/>)}
    </g>
    <circle r="6" fill="#889c98"/><circle r="3" fill="#fbf4dc"/>
  </g>;
}

function Car() {
  return <g className="driving">
    <ellipse cx="187" cy="154" rx="189" ry="9" fill="#081f24" opacity=".64"/>
    <path d="M14 90H357V120H14Z" fill="#0a2225"/>
    <g className="chassis">
      {/* Roof sign, body panels and the dark inner wheel arches. */}
      <path d="M132 19L137 -7Q137 -11 142 -11H173Q178 -11 178 -6L183 19Z" fill="#fffbea" stroke="#233a3c" strokeWidth="3"/>
      <path d="M151 -5V10H164" fill="none" stroke="#df4326" strokeWidth="5"/>
      <path d="M60 25Q66 18 83 17Q162 10 195 19Q215 24 273 66L329 75Q353 80 360 94L365 114L358 126L340 128Q335 74 294 80Q261 82 257 129H117Q112 81 75 80Q34 80 31 126L7 119L6 94L12 71Z" fill="url(#paint)"/>
      <path d="M11 72L59 23H47Q40 24 40 27L46 32L16 59Z" fill="#193638"/>
      <path d="M24 66L64 29Q69 24 81 24Q160 18 191 24Q212 29 265 66Z" fill="#132f32"/>
      <path d="M40 62L70 32Q73 29 81 29L117 27L109 62ZM128 27Q174 25 189 29Q204 32 243 62H122Z" fill="url(#glass)"/>
      <path d="M77 30L94 29L67 62H51ZM141 28H168L140 62H127ZM178 28L185 29L158 62H152Z" fill="#f3f6e7" opacity=".3"/>
      <path d="M73 62V51Q73 44 80 44H83Q89 44 89 51V62M146 62V49Q146 41 152 41H158Q163 41 163 49V62M202 62L206 55L219 62" fill="#214347"/>
      <path d="M25 68H268L331 77L266 72H26Z" fill="#ffce7c"/>
      <path d="M119 118L114 93L117 67M232 68Q241 90 233 118H119" fill="none" stroke="#a63e20" strokeWidth="1.5"/>
      <path d="M215 65L224 56Q230 52 237 58L239 63L231 67H216Z" fill="#163137"/>
      <path d="M218 61Q227 51 236 60Z" fill="#ff9045"/>
      <rect x="128" y="74" width="18" height="4" rx="2" fill="#713826"/>
      <rect x="87" y="74" width="16" height="4" rx="2" fill="#713826"/>
      <path d="M11 74H31L25 91H6Z" fill="#b32d20"/><path d="M10 77H25L21 82H9Z" fill="#fff4c2"/>
      <path d="M327 81Q353 82 357 96H341Q334 96 327 81Z" fill="#fff3c3" stroke="#ab4a22" strokeWidth="2"/>
      <path d="M359 98H348L350 105H362ZM6 108H30L27 124L5 119ZM345 108H368L365 122L342 126Z" fill="#193439"/>
      <path d="M29 128Q29 78 75 78Q117 78 119 122H255Q257 78 299 78Q343 78 344 128H336Q332 86 299 86Q264 86 263 130H111Q110 86 75 86Q39 86 37 128Z" fill="#23393b"/>
      <path d="M121 114H229L124 108Z" fill="#ffab59"/>
    </g>
    <Wheel x={74}/><Wheel x={299}/>
  </g>;
}

function Pines({x, y, scale, count, color}) {
  return <g transform={`translate(${x} ${y}) scale(${scale})`} fill={color}>
    {Array.from({length:count}, (_, i) =>
      <use href="#pine" key={i} transform={`translate(${i*35} ${Math.sin(i*2)*6}) scale(${.55 + .53*Math.abs(Math.cos(i*5.22))})`}/>)}
  </g>;
}

export function DriveScene({paused = false}) {
  return <svg className={`drive-scene${paused ? ' paused' : ''}`} viewBox="0 0 720 620" aria-hidden="true" preserveAspectRatio="xMidYMax meet">
    <defs>
      <linearGradient id="paint" x2="0" y2="1">
        <stop stopColor="#ffad57"/><stop offset=".5" stopColor="#ff722d"/><stop offset="1" stopColor="#d54a19"/>
      </linearGradient>
      <linearGradient id="glass" x2=".3" y2="1"><stop stopColor="#94b6b3"/><stop offset="1" stopColor="#426b70"/></linearGradient>
      <linearGradient id="lake" x2="0" y2="1"><stop stopColor="#d6e0c7"/><stop offset="1" stopColor="#62afaa"/></linearGradient>
      <linearGradient id="sun" x2="0" y2="1"><stop stopColor="#ffae55"/><stop offset="1" stopColor="#ffdc8c"/></linearGradient>
      <path id="pine" d="M0-118L-13-79L-7-82L-21-55L-13-59L-29-31L-17-35L-34-7L-4-13V4H4V-13L31-7L15-36L27-32L11-61L20-56L7-84L13-81Z"/>
      <g id="rail">
        <path d="M0 460H720" stroke="#476964" strokeWidth="13"/>
        <path d="M0 454H720" stroke="#fbebbc" strokeWidth="4"/>
        {[0,144,288,432,576].map(x=><path key={x} d={`M${x} 466v50`} stroke="#345452" strokeWidth="10"/>)}
      </g>
      <g id="brush">
        <path d="M0 615L32 604L69 609L170 589L195 598L269 582L298 593L320 589L372 610L473 589L512 598L568 581L610 588L643 582L675 597L720 615V650H0Z" fill="#113d3a"/>
        <path d="M10 613l75-5m49-8l47-9m248 16l54-14m57-4l32-8m38 11l28-9" stroke="#5c8871" strokeWidth="5"/>
      </g>
    </defs>
    <circle cx="542" cy="172" r="105" fill="#ffdc89" opacity=".2"/>
    <circle cx="542" cy="172" r="83" fill="url(#sun)"/>
    <g className="wisps" fill="#fffbee" opacity=".86">
      <path d="M274 174Q301 168 315 169Q332 149 360 163Q385 127 420 162Q449 158 457 168L544 174Z"/>
      <path d="M-30 120Q0 112 20 112Q37 94 59 110Q103 69 127 108Q149 104 163 114L254 120Z"/>
      <path d="M548 100L617 94Q630 80 649 87Q681 49 710 89L802 100Z"/>
    </g>
    <g className="flock" stroke="#295454" fill="none" strokeWidth="2.7" strokeLinecap="round">
      <path d="M343 83q12 0 17 8q4-10 13-12M379 62q9 0 13 6q3-8 11-9M407 90q7 0 10 5q1-5 8-7"/>
    </g>
    <path fill="#a2c0b5" d="M-700 292L-40 172L5 195L80 155L207 245L249 225L330 267L451 185L492 206L614 126L670 176L799 110L1410 334V355H-700Z"/>
    <path fill="#dce2c8" d="M-1 199L80 155L158 211L97 185L116 206L64 178ZM526 184L614 126L669 175L628 154L639 174L598 151L565 180L576 162Z"/>
    <path fill="#709e96" d="M-700 220L-24 152L50 196L119 218L165 207L296 284L378 255L432 268L502 237L571 249L731 181L1410 270V349H-700Z"/>
    <path fill="#48817b" d="M-700 200L42 260L124 246L282 298L332 293L388 322L481 290L549 272L646 227L741 205L1400 182V365H-700Z"/>
    <path fill="url(#lake)" d="M-700 337H1420V468H-700Z"/>
    <g stroke="#f8f2d3" strokeWidth="3" strokeLinecap="round" opacity=".85">
      <path d="M301 349h108m38 6h132m-284 18h56m22-6h120m-40 11h55m-152 21h120m-62 10h25m-226-17h76"/>
    </g>
    <path fill="#276462" d="M-700 303L12 230L127 275L245 310L290 331L390 345L-700 360ZM1420 202L724 208L608 298L569 328L459 342H1410Z"/>
    <Pines x={-50} y={296} count={11} scale={.46} color="#276462"/>
    <Pines x={93} y={315} count={16} scale={.26} color="#276462"/>
    <Pines x={602} y={308} count={9} scale={.67} color="#276462"/>
    <path fill="#175153" d="M-700 305L30 300L97 342L241 369L308 374L-700 390ZM1410 234L720 268L662 345L527 360L1410 396Z"/>
    <Pines x={-55} y={348} count={6} scale={1.05} color="#175153"/>
    <Pines x={85} y={362} count={7} scale={.55} color="#175153"/>
    <Pines x={626} y={343} count={6} scale={1.08} color="#175153"/>
    <path fill="#387b61" d="M-700 330L55 354L196 394L291 431L482 421L721 366L1410 327V520H-700Z"/>
    <Pines x={-414} y={445} count={10} scale={1.75} color="#103f40"/>
    <Pines x={571} y={423} count={3} scale={1.15} color="#164b46"/>
    <Pines x={674} y={441} count={10} scale={2.35} color="#103f40"/>
    <path fill="#83a85d" d="M-720 432L0 412L129 389L235 420L424 436L566 408L767 385L1410 410V514H-720Z"/>
    <path fill="#e7c66e" d="M-720 487L94 433L228 472L437 449L525 469L690 424L1410 460V517H-720Z"/>
    <g className="moving-rail">{[-1,0,1,2].map(i=><use key={i} href="#rail" x={i*720}/>)}</g>
    <path fill="#33494c" d="M-720 502H1440V620H-720Z"/>
    <path stroke="#f8db92" strokeWidth="5" d="M-720 508H1440M-720 594H1440"/>
    <path className="lane" stroke="#fff6dc" strokeWidth="8" strokeDasharray="134 116" d="M-720 563H1440"/>
    <g transform="translate(169 375)"><Car/></g>
    <g className="moving-brush">{[-1,0,1,2].map(i=><use key={i} href="#brush" x={i*720}/>)}</g>
  </svg>;
}
