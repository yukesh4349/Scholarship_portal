function previewFile(inputId, imgId){
  const input = document.getElementById(inputId);
  const img = document.getElementById(imgId);
  if (!input || !img) return;
  input.addEventListener('change', () => {
    const file = input.files[0];
    if (file){
      const reader = new FileReader();
      reader.onload = e => { img.src = e.target.result; img.style.display='block'; };
      reader.readAsDataURL(file);
    }
  });
}
