document.addEventListener("DOMContentLoaded", () => {
  const menuButton = document.getElementById("menuButton");
  const sidebar = document.getElementById("sidebar");
  if (menuButton && sidebar) {
    menuButton.addEventListener("click", () => sidebar.classList.toggle("open"));
  }

  document.querySelectorAll(".confirm").forEach((button) => {
    button.addEventListener("click", (event) => {
      if (!window.confirm(button.dataset.confirm || "Are you sure?")) event.preventDefault();
    });
  });

  document.querySelectorAll('input[type="file"][data-preview]').forEach((input) => {
    input.addEventListener("change", () => {
      const image = document.querySelector(input.dataset.preview);
      if (input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = (event) => { image.src = event.target.result; image.style.display = "block"; };
        reader.readAsDataURL(input.files[0]);
      }
    });
  });
});
