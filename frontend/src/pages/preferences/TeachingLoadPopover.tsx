import type { PreferenceLoadStatusLevel } from '@/services'
import { Modal } from '@/components/Modal'
import {
  loadLevelLabel,
  teachingLoadSummary,
  type TeachingLoadReview,
} from '@/pages/preferences/teachingLoadReview'
import './TeachingLoadPopover.css'

type TeachingLoadPopoverProps = {
  review: TeachingLoadReview
  onClose: () => void
}

export function TeachingLoadPopover({
  review,
  onClose,
}: TeachingLoadPopoverProps) {
  return (
    <Modal open title={review.facultyName} onClose={onClose} size="sm">
      <div className="teaching-load-popover">
        <p className="teaching-load-popover__summary">
          {teachingLoadSummary(review)}
        </p>
        <ul className="teaching-load-popover__list">
          {review.items.map((item) => (
            <li
              key={`${item.offeringId}-${item.preferenceRank}`}
              className={[
                'teaching-load-popover__item',
                item.offeringId === review.focusOfferingId
                  ? 'teaching-load-popover__item--focus'
                  : '',
              ]
                .filter(Boolean)
                .join(' ')}
            >
              <div className="teaching-load-popover__course">
                <span className="teaching-load-popover__code">{item.courseCode}</span>
                {item.courseName ? (
                  <span className="teaching-load-popover__name">{item.courseName}</span>
                ) : null}
              </div>
              <div className="teaching-load-popover__meta">
                <span>{item.batchLabel || '—'}</span>
                <span>Sec {item.sectionCode}</span>
                <LoadLevelChip level={item.level} />
              </div>
            </li>
          ))}
        </ul>
        {review.items.length === 0 ? (
          <p className="teaching-load-popover__empty">No Pref-1 assignments found.</p>
        ) : null}
      </div>
    </Modal>
  )
}

function LoadLevelChip({ level }: { level: PreferenceLoadStatusLevel }) {
  return (
    <span
      className={`teaching-load-popover__chip teaching-load-popover__chip--${level}`}
    >
      {loadLevelLabel(level)}
    </span>
  )
}
