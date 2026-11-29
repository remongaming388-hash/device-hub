function showSetupMessage(){
  alert("এটি এখনো Frontend Demo। পরের ধাপে নিরাপদ Google Login, Backend এবং Device Pairing যুক্ত করা হবে।");
}
document.getElementById("addDevice").addEventListener("click", showSetupMessage);
document.getElementById("emptyAdd").addEventListener("click", showSetupMessage);
