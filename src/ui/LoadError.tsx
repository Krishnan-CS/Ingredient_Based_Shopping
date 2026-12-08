/** Shown when the catalog service cannot be reached or fails. Never shown as "no products match". */
export function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="load-error" role="alert">
      <p className="empty-title">Couldn’t load products.</p>
      <p>The catalog service didn’t respond. Your filters are kept; try again in a moment.</p>
      <button type="button" className="button" onClick={onRetry}>
        Try again
      </button>
    </div>
  )
}
