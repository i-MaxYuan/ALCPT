var passRegId = false;
var passIdentity = false;
var passPrivilege = true;
var passStuID = false;

function checkID(input, errorID) {
    var error = document.getElementById(errorID);
    var valid = input.value.length > 8;
    error.textContent = valid ? "" : (input.value ? error.dataset.short : error.dataset.required);
    error.style.display = valid ? "none" : "block";
    return valid;
}

function valid_ID(input) {
    passRegId = checkID(input, "invalid_id");
    data_valid();
}

function valid_stuID(input) {
    passStuID = checkID(input, "invalid_stu_id");
    data_valid();
}

function privilege_not_empty() {
    passPrivilege = !!document.querySelector('.create-user-form input[name="privileges"]:checked');
    document.getElementById("privilege_invalid").style.display = passPrivilege ? "none" : "block";
    data_valid();
}

function is_student() {
	var stuID = document.getElementById("stu_id");
	var department = document.getElementById("department");
	var squadron = document.getElementById("squadron");
	var grade = document.getElementById("grade");
	var identity = document.getElementById("identity");

	if (identity.value === "2") {
		stuID.disabled = false;
		department.disabled = false;
		squadron.disabled = false;
		grade.disabled = false;
		passIdentity = true;
	} else {
		stuID.disabled = true;
		stuID.value = "";
		department.disabled = true;
		department.value = "";
		squadron.disabled = true;
		squadron.value = "";
		grade.disabled = true;
		grade.value = "";
		passIdentity = true;
		document.getElementById("invalid_stu_id").innerHTML = "";
		document.getElementById("invalid_stu_id").style.display = "none";
	}
	data_valid();
}

function data_valid() {
	var submit = document.getElementById("submit");
	var identity = document.getElementById("identity");

	if (identity.value === "2") {
		if (
			passRegId === true &&
			passIdentity === true &&
			passPrivilege === true &&
			passStuID === true
		) {
			submit.disabled = false;
		} else {
			submit.disabled = true;
		}
	} else if (identity.value === "1" || identity.value === "3") {
		if (
			passRegId === true &&
			passIdentity === true &&
			passPrivilege === true
		) {
			submit.disabled = false;
		} else {
			submit.disabled = true;
		}
	} else {
		submit.disabled = true;
	}
}
