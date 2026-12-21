// 与后端 Grade IntEnum 的数值保持一致：1-9 为小学/初中年级，10-12 为高中三个年级
export const GRADES = [
  { value: 1, label: '一年级' },
  { value: 2, label: '二年级' },
  { value: 3, label: '三年级' },
  { value: 4, label: '四年级' },
  { value: 5, label: '五年级' },
  { value: 6, label: '六年级' },
  { value: 7, label: '七年级' },
  { value: 8, label: '八年级' },
  { value: 9, label: '九年级' },
  { value: 10, label: '高一' },
  { value: 11, label: '高二' },
  { value: 12, label: '高三' },
]

export function gradeLabel(grade) {
  return GRADES.find((item) => Number(item.value) === Number(grade))?.label || ''
}
