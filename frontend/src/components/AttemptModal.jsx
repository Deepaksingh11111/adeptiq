import { AttemptReview } from './QuizKit'
import { useFetch } from './hooks'
import { ErrorBox, Modal, Spinner } from './ui'

/** Opens one saved attempt (a student's or a public participant's) for review, with the report download. */
export default function AttemptModal({ path, onClose }) {
  const { data, error, loading } = useFetch(path)
  return (
    <Modal title="Submitted quiz" wide onClose={onClose}>
      {loading && <Spinner />}
      <ErrorBox error={error} />
      {data && <AttemptReview snapshot={data.snapshot} reportPath={`${path}/report`} />}
    </Modal>
  )
}
