# How the Meta team decides

For agents that triage feature requests and enhancements, in the pipeline and on a developer’s machine. Start with [PRINCIPLES.md](PRINCIPLES.md), which has the steps, and read [CURRENT.md](CURRENT.md) before relying on an older ticket.

## Where it comes from

About 1,880 closed Meta Trac tickets (fixed and declined requests, and wontfix bugs) with their full threads and commits, and the posts, comments and handbook pages on make.wordpress.org/meta, up to December 2026. 210 requests were set aside before anyone read the rest, for the test below. A second pass opened the cited tickets and corrected the principles.

## How far to trust it

Agents predicted past decisions they had not seen: 166 requests decided on their merits, 88 accepted and 78 declined, two runs each. The score is the average of the hit rates on accepted and declined requests, so guessing scores 50 percent.

| The agent read | No guide | These principles | Earlier guide (#82) |
| --- | --- | --- | --- |
| The request only | 76.7% | 80.8% | 80.0% |
| The request and its discussion | 84.4% | 85.7% | 85.3% |

- **Reading the discussion helps more than either guide.** The two guides are level. With the discussion, neither has a proven gain over no guide; what it adds there is a shared vocabulary and precedents to point to.
- **Confidence is the useful signal.** With the principles and the discussion, calls made with at least 80 percent confidence covered 45 percent of the requests, and 147 of 148 were right. Below that, ask a person.
- **Suggested smaller versions are weaker:** 46 of 64 were for requests that were in fact accepted.
- Expect less on open tickets. The easy ones are already closed.

The wording tested differs slightly from what is here: the steps, two rows of the table of smaller versions, one example in G15, “Ask a person” and `CURRENT.md` came later. So did corrections to the years of nine tickets.

## Keeping it current

A person changes it through pull requests; unattended runs only report what is out of date. When a person overrules a recommendation, add that ticket as a counterexample, or change the principle if it keeps happening.
