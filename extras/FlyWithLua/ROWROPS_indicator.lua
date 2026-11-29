-- On-screen ROW/ROPS status badge (FlyWithLua) for the ToLiss A320 mod.
-- Writes only AirbusFBW/ROWROPSwitch, and only when you use the selector.
--   green  ROW/ROP ON            airframe has it and the switch is on (stays)
--   amber  ROW/ROP OFF           airframe has it, switch is off (stays)
--   grey   ROW/ROP NOT FITTED    this livery doesn't have it (stays)
-- Show/hide: command FlyWithLua/rowrops/toggle_indicator, or the Macros menu.
-- ROW/ROP SEL (runway condition): click the line under the badge, or bind
-- FlyWithLua/rowrops/rwy_cond_toggle. 0 = WET (default), 1 = DRY.

-- Only run with this A320; other aircraft get nothing.
local probe = io.open(AIRCRAFT_PATH .. "plugins/AirbusFBW_A320_XP11/win_x64/AirbusFBW_A320_XP11.xpl", "rb")
if not probe then return end
probe:close()

local visible = true
local text, red, green, blue = nil, 1, 1, 1
local refs = {}
local selector = nil        -- 0 = WET, 1 = DRY, nil = not shown

local function read_int(name)
	if not refs[name] then refs[name] = XPLMFindDataRef(name) end
	if not refs[name] then return nil end
	return XPLMGetDatai(refs[name])
end

function rowrops_indicator_update()
	local fitted = read_int("AirbusFBW/HasROWROPS")
	if fitted == 1 then selector = read_int("AirbusFBW/ROWROPSwitch") else selector = nil end
	if fitted == nil then
		text = nil
		return
	end

	local state, tosurv = "none", nil
	if fitted == 1 then
		if read_int("AirbusFBW/ROPROWSwitchOHP") == 1 then state = "on" else state = "off" end
		tosurv = read_int("AirbusFBW/TOS2SwitchOHP")
	end

	if state == "on" then
		text, red, green, blue = "ROW/ROP ON", 0.2, 1.0, 0.3
	elseif state == "off" then
		text, red, green, blue = "ROW/ROP OFF", 1.0, 0.7, 0.0
	else
		text, red, green, blue = "ROW/ROP NOT FITTED", 0.75, 0.75, 0.75
	end

	if text and fitted == 1 then
		if tosurv == 1 then text = text .. "   T.O SURV ON" else text = text .. "   T.O SURV OFF" end
	end
end

function rowrops_indicator_draw()
	if visible and text then
		draw_string(20, SCREEN_HIGHT - 60, text, red, green, blue)
		if selector == 0 then
			draw_string(20, SCREEN_HIGHT - 80, "[ ROW/ROP SEL: WET ]  click to change", 0.3, 0.8, 1.0)
		elseif selector then
			draw_string(20, SCREEN_HIGHT - 80, "[ ROW/ROP SEL: DRY ]  click to change", 1.0, 1.0, 1.0)
		end
	end
end

function rowrops_rwy_cond_toggle()
	if read_int("AirbusFBW/HasROWROPS") ~= 1 then return end
	local current = read_int("AirbusFBW/ROWROPSwitch")
	if current == nil then return end
	local new = 0
	if current == 0 then new = 1 end
	XPLMSetDatai(refs["AirbusFBW/ROWROPSwitch"], new)
	selector = new
end

-- Clicking the selector line toggles it; the click is not passed to the cockpit.
function rowrops_indicator_click()
	if MOUSE_STATUS ~= "down" or not visible or selector == nil then return end
	if MOUSE_X >= 20 and MOUSE_X <= 270 and MOUSE_Y >= SCREEN_HIGHT - 85 and MOUSE_Y <= SCREEN_HIGHT - 66 then
		rowrops_rwy_cond_toggle()
		RESUME_MOUSE_CLICK = true
	end
end

function rowrops_indicator_toggle()
	visible = not visible
end

do_often("rowrops_indicator_update()")
do_on_mouse_click("rowrops_indicator_click()")
create_command("FlyWithLua/rowrops/rwy_cond_toggle", "ROW/ROP SEL: toggle WET/DRY",
	"rowrops_rwy_cond_toggle()", "", "")
do_every_draw("rowrops_indicator_draw()")
create_command("FlyWithLua/rowrops/toggle_indicator", "Show/hide the ROW/ROPS badge",
	"rowrops_indicator_toggle()", "", "")
add_macro("ROW/ROPS badge: show/hide", "rowrops_indicator_toggle()")
