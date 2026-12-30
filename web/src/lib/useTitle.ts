import { useEffect } from 'react'

import { SITE_NAME, TAGLINE } from './site'

/** Set the browser tab title for the current page. */
export function useTitle(title: string | null) {
  useEffect(() => {
    document.title = title ? `${title} · ${SITE_NAME}` : `${SITE_NAME}: ${TAGLINE}`
  }, [title])
}
