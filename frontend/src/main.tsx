import {createRoot} from 'react-dom/client'
import {BrowserRouter,Routes,Route,Link,useParams} from 'react-router-dom'
import '@fontsource-variable/geist'
import './style.css'
import {Dashboard,Header} from './Desk'
import {Create,Review} from './Input'
import {Workspace} from './Workspace'
import {useDesk} from './store'
function Missing(){return <><Header/><main className="desk"><h1>Page unavailable</h1><Link to="/">Return to project desk</Link></main></>}
function ProjectRoute(){const {id,module}=useParams();const p=useDesk(s=>s.projects.find(x=>x.id===id));return p?module==='review'?<Review key={id} p={p}/>:<Workspace key={id} p={p}/>:<Missing/>}
createRoot(document.getElementById('root')!).render(<BrowserRouter><Routes><Route path="/" element={<Dashboard/>}/><Route path="/examples" element={<Dashboard library/>}/><Route path="/new" element={<Create/>}/><Route path="/project/:id/:module?" element={<ProjectRoute/>}/><Route path="*" element={<Missing/>}/></Routes></BrowserRouter>)
