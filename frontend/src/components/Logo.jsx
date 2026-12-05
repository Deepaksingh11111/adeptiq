/** Adeptiq logo. The artwork ships on a white (light) or black (dark) background, so the two
    images are blended into whatever surface they sit on instead of showing a box. */
export default function Logo({ className = 'h-10' }) {
  return (
    <>
      <img src="/logo-light.jpg" alt="Adeptiq - Learning that evolves with you" className={`${className} w-auto mix-blend-multiply dark:hidden`} />
      <img src="/logo-dark.jpg" alt="" aria-hidden="true" className={`${className} hidden w-auto mix-blend-screen dark:block`} />
    </>
  )
}
