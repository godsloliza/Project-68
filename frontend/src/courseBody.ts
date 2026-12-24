/** teacher_id มีเฉพาะเมื่อ admin เห็นช่องเลือกผู้สอน */
export function courseBody({ teacher_id, ...values }: Record<string, string>) {
  return teacher_id ? { ...values, teacher_id: Number(teacher_id) } : values
}
