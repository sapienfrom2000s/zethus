import { useEffect, useState } from 'react'
import { fetchSignedInEmail } from './api.ts'
import Header from './components/Header.tsx'
import JobList from './components/JobList.tsx'
import JobPage from './components/JobPage.tsx'
import LoginForm from './components/LoginForm.tsx'
import NotFound from './components/NotFound.tsx'

function Page() {
  const path = window.location.pathname
  if (path === '/') {
    return <JobList />
  }
  const job = /^\/jobs\/([0-9]+)$/.exec(path)
  if (job) {
    return <JobPage id={job[1]} />
  }
  return <NotFound />
}

function App() {
  const [email, setEmail] = useState<string | null>(null)
  const [state, setState] = useState<'loading' | 'failed' | 'ready'>('loading')

  function loadEmail() {
    fetchSignedInEmail()
      .then((found) => {
        setEmail(found)
        setState('ready')
      })
      .catch(() => setState('failed'))
  }

  useEffect(loadEmail, [])

  return (
    <>
      <Header email={email} onSignOut={loadEmail} />
      <main>
        {state === 'loading' && <p>Loading...</p>}
        {state === 'failed' && <p role="alert">Could not reach the server.</p>}
        {state === 'ready' && (email ? <Page /> : <LoginForm onSignIn={loadEmail} />)}
      </main>
    </>
  )
}

export default App
