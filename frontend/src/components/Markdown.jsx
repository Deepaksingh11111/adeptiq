import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// react-markdown does not render raw HTML, so AI/imported lesson text cannot inject script.
export default function Markdown({ children }) {
  return <div className="prose-lesson"><ReactMarkdown remarkPlugins={[remarkGfm]}>{children || ''}</ReactMarkdown></div>
}
