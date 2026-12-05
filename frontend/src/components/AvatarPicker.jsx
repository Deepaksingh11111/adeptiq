import { useRef } from 'react'
import { Camera } from 'lucide-react'
import { Avatar } from './ui'

/** Resizes the chosen image to 160px on a canvas and returns a compact JPEG data URL. */
export function resizeToDataUrl(file, size = 160) {
  return new Promise((resolve, reject) => {
    if (!file.type.startsWith('image/')) return reject(new Error('Please choose an image file'))
    const img = new Image()
    const url = URL.createObjectURL(file)
    img.onload = () => {
      const s = Math.min(img.width, img.height)
      const c = Object.assign(document.createElement('canvas'), { width: size, height: size })
      c.getContext('2d').drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, 0, 0, size, size)
      URL.revokeObjectURL(url)
      resolve(c.toDataURL('image/jpeg', 0.85))
    }
    img.onerror = () => reject(new Error('Could not read that image'))
    img.src = url
  })
}

export default function AvatarPicker({ user, onChange, onError }) {
  const ref = useRef(null)
  return (
    <div className="relative inline-block">
      <Avatar user={user} size={88} />
      <button type="button" onClick={() => ref.current.click()} aria-label="Change avatar" className="absolute -bottom-1 -right-1 rounded-full bg-brand-600 p-1.5 text-white shadow"><Camera size={14} /></button>
      <input ref={ref} type="file" accept="image/*" hidden onChange={async (e) => {
        const f = e.target.files[0]; e.target.value = ''
        if (!f) return
        try { onChange(await resizeToDataUrl(f)) } catch (x) { onError?.(x) }
      }} />
    </div>
  )
}
