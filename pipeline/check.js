const fs=require('fs'),zlib=require('zlib');const Engine=require('../site/engine.js');
const ab=f=>{const b=zlib.gunzipSync(Buffer.from(fs.readFileSync('site/'+f,'utf8'),'base64'));return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)};
const L={mlb:['players.txt',{B:'bat.txt',P:'pit.txt'},'TM'],nba:['nba_players.txt',{N:'nba.txt'},'TN'],nfl:['nfl_players.txt',{F:'nfl.txt'},'TF']};
const lg=process.argv[2],K=+process.argv[3]||300;
const meta=JSON.parse(Buffer.from(ab(L[lg][0])).toString());const bufs={};for(const r in L[lg][1])bufs[r]=ab(L[lg][1][r]);
// team mode: merge franchises onto the player list, as the site does
if(fs.existsSync('site/'+lg+'_teams_meta.txt')){const tm=JSON.parse(Buffer.from(ab(lg+'_teams_meta.txt')).toString());
 if(tm.offset!==meta.players.length){console.log('FAIL team offset',tm.offset,meta.players.length);process.exit(1);}
 meta.players.push(...tm.teams);bufs[tm.role]=ab(lg+'_teams.txt');}
const E=new Engine(bufs,meta);
if(lg==='mlb'&&fs.existsSync('site/pa.txt')){   // plate-appearance file must line up with the hitter game rows
 if(!E.setPA(ab('pa.txt'))){console.log('FAIL pa.txt count differs from hitter game rows');process.exit(1);}
 const B=E.data.B;let off=0;
 for(let i=0;i<B.n;i++){let h=0,hr=0,bb=0,so=0;for(let k=E.paStart[i];k<E.paStart[i+1];k++){const x=E.pas[k]&15;if(x>=2&&x<=5)h++;if(x===5)hr++;if(x===6||x===12)bb++;if(x===1)so++;}
  if(h!==B.H[i]||hr!==B.HR[i]||bb!==B.BB[i]||so!==B.SO[i])off++;}
 if(off){console.log('FAIL pa.txt misaligned on',off,'rows');process.exit(1);} else console.log('pa.txt aligned with every hitter game row');}
const all=[];meta.players.forEach((p,i)=>p.s.forEach(s=>all.push([i,s])));
let seed=11;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
let ok=0,bad=[];const t0=Date.now();
for(let k=0;k<K;k++){const [i,s]=all[Math.floor(rnd()*all.length)];const r=E.run(s[3]);
 if(r.hits.length===1&&r.hits[0].p===i)ok++;else bad.push([meta.players[i].n,s[0],s[1],r.hits.length,r.hits.slice(0,3).map(h=>meta.players[h.p].n)]);}
const pass=ok>=Math.floor(K*0.99);
// every "last night's distinction" is checked, not a sample
let rbad=0;const RI=(meta.recent&&meta.recent.items)||[];
for(const [i,k] of RI){const p=meta.players[i],s=p&&p.s[k];const r=s?E.run(s[3]):{hits:[]};if(!(r.hits.length===1&&r.hits[0].p===i)){rbad++;console.log('recent FAIL',p&&p.n,s&&s[0]);}}
console.log(rbad?'FAIL':'PASS',lg,'recent',RI.length-rbad,'of',RI.length,meta.recent?meta.recent.day:'');
if(rbad)process.exitCode=1;console.log(pass?'PASS':'FAIL',lg,'stats',all.length,'ok',ok,'of',K,Math.round((Date.now()-t0)/K),'ms/query');console.log(JSON.stringify(bad.slice(0,6),null,1));

if(!(ok>=Math.floor(K*0.99)))process.exit(1);
