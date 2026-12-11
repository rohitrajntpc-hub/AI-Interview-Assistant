export function speechSentences(value: string) {
  const text = value
    .replace(/\x60{3}[\s\S]*?\x60{3}/g, 'I’ve put the code on screen.')
    .replace(/^\s*(?:\d+[.)]|[-*+#>]+)\s+/gm, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\b(?:(?:your\s+)?score(?:\s+(?:was|is|of))?\s*)?\d+(?:[.,]\d+)?\s*(?:\/\s*10\b|out of 10\b)[.!]?/gi, '')
    .replace(/[*_~#\x60|<>]|\p{Extended_Pictographic}/gu, '')
    .replace(/\s+/g, ' ').trim()
  return text.split(/(?<=[.!?])\s+/u).filter(Boolean)
}

export function voiceVariation(index: number, rate: number, pitch: number, style: string) {
  const variation = [0, -.035, .025][index % 3] * (style === 'friendly' ? 1 : .7)
  return { rate: Math.min(2, Math.max(.5, rate + variation)), pitch: Math.min(2, Math.max(0, pitch + variation * 1.4)) }
}
