import Header from './components/Header.tsx'
import JobList from './components/JobList.tsx'
import JobPage from './components/JobPage.tsx'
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
  return (
    <>
      <Header />
      <main>
        <Page />
      </main>
    </>
  )
}

export default App
