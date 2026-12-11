import { motion, useReducedMotion } from 'framer-motion'
import { defaultPersona, type Persona } from '../services/personas'

export function InterviewAvatar({ speaking, listening = false, thinking = false, encouraged = false, persona = defaultPersona, compact = false }: {
  speaking: boolean; listening?: boolean; thinking?: boolean; encouraged?: boolean; persona?: Persona; compact?: boolean
}) {
  const reduceMotion = useReducedMotion()
  return <div className={'avatar-scene avatar-' + persona.avatarId + (compact ? ' avatar-compact' : '')}
    data-listening={listening} data-thinking={thinking} data-encouraged={encouraged} aria-hidden="true">
    <span className="avatar-orbit orbit-large" /><span className="avatar-orbit orbit-small" />
    <span className="avatar-star star-one">✦</span><span className="avatar-star star-two">✦</span>
    <motion.div className="avatar-robot" animate={reduceMotion ? undefined : { y: [0, -8, 0] }}
      transition={{ repeat: Infinity, duration: 4, ease: 'easeInOut' }}>
      <div className="robot-antenna" />
      <div className="robot-ear ear-left" /><div className="robot-ear ear-right" />
      <div className="robot-shell"><div className="robot-visor">
        <div className="robot-eyes"><i /><i /></div>
        <motion.div className="robot-mouth" animate={speaking && !reduceMotion ? { scaleY: [1, 2, 1] } : { scaleY: 1 }}
          transition={{ repeat: speaking && !reduceMotion ? Infinity : 0, duration: .55 }} />
      </div></div>
      <div className="robot-body"><i /></div>
    </motion.div>
  </div>
}
