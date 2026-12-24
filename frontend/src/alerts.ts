import Swal from 'sweetalert2/dist/sweetalert2.esm.js' // รุ่นที่ไม่แทรก CSS เอง สไตล์จึงมาจากระบบดีไซน์ได้
import { errorText } from './api'

// ข้อความทุกอย่างส่งผ่าน titleText และ text เท่านั้น ห้ามใช้ title, html หรือ footer
// เพราะสามช่องนั้นแปลงเป็น HTML และข้อความของเรามีชื่อที่ผู้ใช้ตั้งเอง

type Kind = 'success' | 'error'
let asking = false
let waiting: [string, Kind] | null = null

/** แจ้งผลสั้น ๆ มุมจอ ข้อผิดพลาดในฟอร์มให้แสดงในฟอร์มแทน */
export function toast(text: string, kind: Kind = 'success') {
  // SweetAlert2 แสดงได้ทีละหน้าต่าง ถ้าแจ้งระหว่างยืนยันอยู่ให้รอจนหน้าต่างนั้นปิด
  if (asking) {
    waiting = [text, kind]
    return
  }
  void Swal.fire({
    toast: true,
    position: 'bottom-end',
    icon: kind,
    text, // ไม่ใช้ชื่อเรื่อง เพราะจะกลายเป็นหัวข้อของหน้า
    timer: kind === 'error' ? 8000 : 5000,
    timerProgressBar: true,
    showConfirmButton: false,
    didOpen: (box) => {
      if (kind === 'success') box.setAttribute('role', 'status')
      box.addEventListener('mouseenter', Swal.stopTimer)
      box.addEventListener('mouseleave', Swal.resumeTimer)
      box.addEventListener('click', () => Swal.close())
    },
  })
}

interface Question {
  title: string
  text: string
  /** ข้อความบนปุ่ม ต้องเป็นข้อความคงที่ */
  action: string
  danger?: boolean
  /** ทำงานระหว่างหน้าต่างเปิดอยู่ ถ้าไม่สำเร็จหน้าต่างจะค้างไว้พร้อมข้อความ */
  run: () => Promise<unknown>
}

/** ถามก่อนทำสิ่งที่มีผลกับคนอื่นหรือย้อนกลับยาก */
export async function confirm({ title, text, action, danger, run }: Question) {
  asking = true
  try {
    await Swal.fire({
      titleText: title,
      text,
      icon: danger ? 'warning' : 'question',
      showCancelButton: true,
      confirmButtonText: action,
      cancelButtonText: 'ยกเลิก',
      focusCancel: true,
      reverseButtons: true,
      buttonsStyling: false,
      heightAuto: false,
      customClass: { confirmButton: `btn ${danger ? 'btn-danger' : 'btn-primary'}`, cancelButton: 'btn btn-quiet' },
      showLoaderOnConfirm: true,
      allowOutsideClick: () => !Swal.isLoading(),
      allowEscapeKey: () => !Swal.isLoading(),
      preConfirm: async () => {
        try {
          await run()
          return true
        } catch (problem) {
          Swal.showValidationMessage(' ')
          const box = Swal.getValidationMessage()
          box?.setAttribute('role', 'alert')
          if (box) box.textContent = errorText(problem) // showValidationMessage รับเป็น HTML จึงใส่เอง
          return false
        }
      },
    })
  } finally {
    asking = false
    if (waiting) toast(...waiting)
    waiting = null
  }
}

/** ปิดหน้าต่างยืนยันที่ค้างอยู่เมื่อเปลี่ยนหน้า */
export function closeConfirm() {
  if (asking) Swal.close()
}
