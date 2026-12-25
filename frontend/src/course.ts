/** ข้อมูลตัวอย่างขึ้นต้นทั้งรหัสและชื่อด้วยคำเดียวกัน แสดงคำนั้นครั้งเดียว */
export function courseName(code: string, name: string): string {
  const mark = `${code.split(' ')[0]}: `
  return name.startsWith(mark) ? name.slice(mark.length) : name
}

export const courseTitle = (code: string, name: string) => `${code} ${courseName(code, name)}`
