/** The Ask page, until AI search is available (product-browsing, "Navigation between pages"). */
export function AskView() {
  return (
    <section className="ask" aria-labelledby="ask-heading">
      <h1 id="ask-heading" className="detail-name">
        Ask
      </h1>
      <p>
        Coming soon: describe what you are looking for, such as “muesli with low added sugars and high protein”, and
        we will set the filters for you.
      </p>
      <p>
        <a href="#/">Browse products</a> with the filters in the meantime.
      </p>
    </section>
  )
}
