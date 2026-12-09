import DefaultTheme from 'vitepress/theme'
import { getScrollOffset, inBrowser } from 'vitepress'
import './custom.css'

function redirectLegacyHeading() {
  // Old heading URLs contain the percent-encoded punctuation removed from the docs.
  const oldHash = window.location.hash
  const hash = oldHash.replace(/-%E2%80%94-/gi, '-')
  if (hash === oldHash) return

  const heading = document.getElementById(hash.slice(1))
  if (!heading) return

  history.replaceState(history.state, '', hash)
  window.scrollBy(0, heading.getBoundingClientRect().top - getScrollOffset())
}

export default {
  extends: DefaultTheme,
  enhanceApp({ router }) {
    if (!inBrowser) return

    router.onAfterRouteChange = () => requestAnimationFrame(redirectLegacyHeading)
    window.addEventListener('hashchange', redirectLegacyHeading)
  },
}
