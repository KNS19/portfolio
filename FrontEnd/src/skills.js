export const isSoftSkills = (group) => (typeof group === 'string' ? group : group?.en) === 'Soft Skills'

export function localizedSkill(item) {
  if (typeof item !== 'string') return item
  const separator = item.indexOf(' / ')
  if (separator < 0) return { th: item, en: item }
  const th = item.slice(0, separator)
  const en = item.slice(separator + 3)
  return /[ก-๙]/.test(th) && /[a-z]/i.test(en) ? { th, en } : { th: item, en: item }
}
