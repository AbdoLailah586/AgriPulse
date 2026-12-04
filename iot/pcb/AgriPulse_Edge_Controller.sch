<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE eagle SYSTEM "eagle.dtd">
<eagle version="9.6.2">
<drawing>
<settings>
<setting alwaysvectorfont="no"/>
<setting verticaltext="up"/>
</settings>
<grid distance="0.1" unitdist="inch" unit="inch" style="lines" multiple="1" display="no"/>
<layers>
<layer number="91" name="Nets" color="2" fill="1" visible="yes" active="yes"/>
<layer number="92" name="Busses" color="1" fill="1" visible="yes" active="yes"/>
<layer number="93" name="Pins" color="2" fill="1" visible="yes" active="yes"/>
<layer number="94" name="Symbols" color="4" fill="1" visible="yes" active="yes"/>
<layer number="95" name="Names" color="7" fill="1" visible="yes" active="yes"/>
<layer number="96" name="Values" color="7" fill="1" visible="yes" active="yes"/>
<layer number="97" name="Info" color="7" fill="1" visible="yes" active="yes"/>
<layer number="98" name="Guide" color="6" fill="1" visible="yes" active="yes"/>
</layers>
<schematic xreflabel="%F%N/%S.%C%R" xrefpart="/%S.%C%R">
<libraries>
<library name="AgriPulseLib">
<packages>
<package name="ESP32_30P_25MM">
<description>ESP32 DOIT DevKit V1 30-Pin (Average Standard 25.4mm Row Width)</description>
<wire x1="-14.0" y1="25.5" x2="14.0" y2="25.5" width="0.2032" layer="21"/>
<wire x1="14.0" y1="25.5" x2="14.0" y2="-25.5" width="0.2032" layer="21"/>
<wire x1="14.0" y1="-25.5" x2="-14.0" y2="-25.5" width="0.2032" layer="21"/>
<wire x1="-14.0" y1="-25.5" x2="-14.0" y2="25.5" width="0.2032" layer="21"/>
<wire x1="-4.5" y1="-25.5" x2="4.5" y2="-25.5" width="0.4" layer="51"/>
<text x="-6.0" y="26.5" size="1.27" layer="25">&gt;NAME</text>
<text x="-7.0" y="-28.0" size="1.0" layer="27">&gt;VALUE</text>
<text x="-5.5" y="-23.5" size="1.0" layer="21">USB</text>
<text x="-6.5" y="22.0" size="1.0" layer="21">ANTENNA</text>
<pad name="EN" x="-12.7" y="17.78" drill="1.0" diameter="1.7" shape="square"/><pad name="VP" x="-12.7" y="15.24" drill="1.0" diameter="1.7"/><pad name="VN" x="-12.7" y="12.7" drill="1.0" diameter="1.7"/><pad name="D34" x="-12.7" y="10.16" drill="1.0" diameter="1.7"/><pad name="D35" x="-12.7" y="7.62" drill="1.0" diameter="1.7"/><pad name="D32" x="-12.7" y="5.08" drill="1.0" diameter="1.7"/><pad name="D33" x="-12.7" y="2.54" drill="1.0" diameter="1.7"/><pad name="D25" x="-12.7" y="0.0" drill="1.0" diameter="1.7"/><pad name="D26" x="-12.7" y="-2.54" drill="1.0" diameter="1.7"/><pad name="D27" x="-12.7" y="-5.08" drill="1.0" diameter="1.7"/><pad name="D14" x="-12.7" y="-7.62" drill="1.0" diameter="1.7"/><pad name="D12" x="-12.7" y="-10.16" drill="1.0" diameter="1.7"/><pad name="D13" x="-12.7" y="-12.7" drill="1.0" diameter="1.7"/><pad name="GND1" x="-12.7" y="-15.24" drill="1.0" diameter="1.7"/><pad name="VIN" x="-12.7" y="-17.78" drill="1.0" diameter="1.7"/><pad name="D23" x="12.7" y="-17.78" drill="1.0" diameter="1.7"/><pad name="D22" x="12.7" y="-15.24" drill="1.0" diameter="1.7"/><pad name="TX0" x="12.7" y="-12.7" drill="1.0" diameter="1.7"/><pad name="RX0" x="12.7" y="-10.16" drill="1.0" diameter="1.7"/><pad name="D21" x="12.7" y="-7.62" drill="1.0" diameter="1.7"/><pad name="D19" x="12.7" y="-5.08" drill="1.0" diameter="1.7"/><pad name="D18" x="12.7" y="-2.54" drill="1.0" diameter="1.7"/><pad name="D5" x="12.7" y="0.0" drill="1.0" diameter="1.7"/><pad name="TX2" x="12.7" y="2.54" drill="1.0" diameter="1.7"/><pad name="RX2" x="12.7" y="5.08" drill="1.0" diameter="1.7"/><pad name="D4" x="12.7" y="7.62" drill="1.0" diameter="1.7"/><pad name="D2" x="12.7" y="10.16" drill="1.0" diameter="1.7"/><pad name="D15" x="12.7" y="12.7" drill="1.0" diameter="1.7"/><pad name="GND2" x="12.7" y="15.24" drill="1.0" diameter="1.7"/><pad name="3V3" x="12.7" y="17.78" drill="1.0" diameter="1.7"/>
</package>
<package name="ADS1115_MODULE">
<description>ADS1115 16-Bit 4-Ch I2C ADC Module (Standard 25.4 x 18 mm)</description>
<wire x1="-9.5" y1="13.0" x2="8.5" y2="13.0" width="0.2032" layer="21"/>
<wire x1="8.5" y1="13.0" x2="8.5" y2="-13.0" width="0.2032" layer="21"/>
<wire x1="8.5" y1="-13.0" x2="-9.5" y2="-13.0" width="0.2032" layer="21"/>
<wire x1="-9.5" y1="-13.0" x2="-9.5" y2="13.0" width="0.2032" layer="21"/>
<text x="-9.0" y="14.0" size="1.27" layer="25">&gt;NAME</text>
<text x="-9.0" y="-15.0" size="1.0" layer="27">&gt;VALUE</text>
<pad name="VDD" x="-7.62" y="11.43" drill="1.0" diameter="1.7" shape="square"/><pad name="GND" x="-7.62" y="8.89" drill="1.0" diameter="1.7"/><pad name="SCL" x="-7.62" y="6.35" drill="1.0" diameter="1.7"/><pad name="SDA" x="-7.62" y="3.81" drill="1.0" diameter="1.7"/><pad name="ADDR" x="-7.62" y="1.27" drill="1.0" diameter="1.7"/><pad name="ALRT" x="-7.62" y="-1.27" drill="1.0" diameter="1.7"/><pad name="A0" x="-7.62" y="-3.81" drill="1.0" diameter="1.7"/><pad name="A1" x="-7.62" y="-6.35" drill="1.0" diameter="1.7"/><pad name="A2" x="-7.62" y="-8.89" drill="1.0" diameter="1.7"/><pad name="A3" x="-7.62" y="-11.43" drill="1.0" diameter="1.7"/>
</package>
<package name="ACS712_MODULE">
<description>ACS712 20A Current Sensor Module Carrier Footprint (31 x 14 mm)</description>
<wire x1="-7.0" y1="16.0" x2="7.0" y2="16.0" width="0.2032" layer="21"/>
<wire x1="7.0" y1="16.0" x2="7.0" y2="-16.0" width="0.2032" layer="21"/>
<wire x1="7.0" y1="-16.0" x2="-7.0" y2="-16.0" width="0.2032" layer="21"/>
<wire x1="-7.0" y1="-16.0" x2="-7.0" y2="16.0" width="0.2032" layer="21"/>
<pad name="VCC" x="-2.54" y="-12.7" drill="1.0" diameter="1.7" shape="square"/>
<pad name="OUT" x="0.0" y="-12.7" drill="1.0" diameter="1.7"/>
<pad name="GND" x="2.54" y="-12.7" drill="1.0" diameter="1.7"/>
<pad name="IP_POS" x="-2.54" y="12.7" drill="1.5" diameter="2.6"/>
<pad name="IP_NEG" x="2.54" y="12.7" drill="1.5" diameter="2.6"/>
<text x="-7.0" y="17.0" size="1.27" layer="25">&gt;NAME</text>
<text x="-7.0" y="-18.0" size="1.0" layer="27">&gt;VALUE</text>
</package>
<package name="LM2596_MODULE">
<description>LM2596 DC-DC Buck Converter Module (Average Standard 43 x 21 mm)</description>
<wire x1="-10.5" y1="21.5" x2="10.5" y2="21.5" width="0.2032" layer="21"/>
<wire x1="10.5" y1="21.5" x2="10.5" y2="-21.5" width="0.2032" layer="21"/>
<wire x1="10.5" y1="-21.5" x2="-10.5" y2="-21.5" width="0.2032" layer="21"/>
<wire x1="-10.5" y1="-21.5" x2="-10.5" y2="21.5" width="0.2032" layer="21"/>
<pad name="IN_POS" x="-7.62" y="19.05" drill="1.3" diameter="2.4" shape="square"/>
<pad name="IN_NEG" x="7.62" y="19.05" drill="1.3" diameter="2.4"/>
<pad name="OUT_POS" x="-7.62" y="-19.05" drill="1.3" diameter="2.4" shape="square"/>
<pad name="OUT_NEG" x="7.62" y="-19.05" drill="1.3" diameter="2.4"/>
<text x="-10.5" y="22.5" size="1.27" layer="25">&gt;NAME</text>
<text x="-10.5" y="-23.5" size="1.0" layer="27">&gt;VALUE</text>
<text x="-8.5" y="15.0" size="1.0" layer="21">IN+   IN-</text>
<text x="-9.0" y="-16.5" size="1.0" layer="21">OUT+ OUT-</text>
</package>
<package name="KF301_2P">
<description>5.08mm 2-Pin Screw Terminal Block</description>
<wire x1="-5.2" y1="4.0" x2="5.2" y2="4.0" width="0.2032" layer="21"/>
<wire x1="5.2" y1="4.0" x2="5.2" y2="-4.0" width="0.2032" layer="21"/>
<wire x1="5.2" y1="-4.0" x2="-5.2" y2="-4.0" width="0.2032" layer="21"/>
<wire x1="-5.2" y1="-4.0" x2="-5.2" y2="4.0" width="0.2032" layer="21"/>
<pad name="1" x="-2.54" y="0" drill="1.3" diameter="2.4" shape="square"/>
<pad name="2" x="2.54" y="0" drill="1.3" diameter="2.4"/>
<text x="-5.0" y="5.0" size="1.27" layer="25">&gt;NAME</text>
<text x="-5.0" y="-6.0" size="1.0" layer="27">&gt;VALUE</text>
</package>
<package name="JST_XH_4P">
<description>JST-XH 4-Pin 2.54mm Connector</description>
<wire x1="-6.2" y1="3.5" x2="6.2" y2="3.5" width="0.2032" layer="21"/>
<wire x1="6.2" y1="3.5" x2="6.2" y2="-3.5" width="0.2032" layer="21"/>
<wire x1="6.2" y1="-3.5" x2="-6.2" y2="-3.5" width="0.2032" layer="21"/>
<wire x1="-6.2" y1="-3.5" x2="-6.2" y2="3.5" width="0.2032" layer="21"/>
<pad name="1" x="-3.81" y="0" drill="1.0" diameter="1.7" shape="square"/>
<pad name="2" x="-1.27" y="0" drill="1.0" diameter="1.7"/>
<pad name="3" x="1.27" y="0" drill="1.0" diameter="1.7"/>
<pad name="4" x="3.81" y="0" drill="1.0" diameter="1.7"/>
<text x="-6.0" y="4.5" size="1.27" layer="25">&gt;NAME</text>
<text x="-6.0" y="-5.5" size="1.0" layer="27">&gt;VALUE</text>
</package>
<package name="JST_XH_3P">
<description>JST-XH 3-Pin 2.54mm Connector</description>
<wire x1="-4.9" y1="3.5" x2="4.9" y2="3.5" width="0.2032" layer="21"/>
<wire x1="4.9" y1="3.5" x2="4.9" y2="-3.5" width="0.2032" layer="21"/>
<wire x1="4.9" y1="-3.5" x2="-4.9" y2="-3.5" width="0.2032" layer="21"/>
<wire x1="-4.9" y1="-3.5" x2="-4.9" y2="3.5" width="0.2032" layer="21"/>
<pad name="1" x="-2.54" y="0" drill="1.0" diameter="1.7" shape="square"/>
<pad name="2" x="0.0" y="0" drill="1.0" diameter="1.7"/>
<pad name="3" x="2.54" y="0" drill="1.0" diameter="1.7"/>
<text x="-4.5" y="4.5" size="1.27" layer="25">&gt;NAME</text>
<text x="-4.5" y="-5.5" size="1.0" layer="27">&gt;VALUE</text>
</package>
<package name="AXIAL_RES">
<description>Through-Hole 1/4W Resistor (10.16mm Pitch)</description>
<wire x1="-3.2" y1="1.2" x2="3.2" y2="1.2" width="0.2032" layer="21"/>
<wire x1="3.2" y1="1.2" x2="3.2" y2="-1.2" width="0.2032" layer="21"/>
<wire x1="3.2" y1="-1.2" x2="-3.2" y2="-1.2" width="0.2032" layer="21"/>
<wire x1="-3.2" y1="-1.2" x2="-3.2" y2="1.2" width="0.2032" layer="21"/>
<pad name="1" x="-5.08" y="0" drill="0.8" diameter="1.6"/>
<pad name="2" x="5.08" y="0" drill="0.8" diameter="1.6"/>
<text x="-3.0" y="1.8" size="1.0" layer="25">&gt;NAME</text>
<text x="-3.0" y="-2.8" size="0.9" layer="27">&gt;VALUE</text>
</package>
<package name="CAP_ELEC">
<description>Electrolytic Decoupling Capacitor (8mm dia, 3.5mm pitch)</description>
<circle x="0" y="0" radius="4.0" width="0.2032" layer="21"/>
<pad name="POS" x="-1.75" y="0" drill="0.9" diameter="1.7" shape="square"/>
<pad name="NEG" x="1.75" y="0" drill="0.9" diameter="1.7"/>
<text x="-3.5" y="4.5" size="1.0" layer="25">&gt;NAME</text>
<text x="-3.5" y="-5.5" size="0.9" layer="27">&gt;VALUE</text>
</package>
</packages>
<symbols>
<symbol name="ESP32_SYM">
<wire x1="-10.16" y1="20.32" x2="10.16" y2="20.32" width="0.254" layer="94"/>
<wire x1="10.16" y1="20.32" x2="10.16" y2="-20.32" width="0.254" layer="94"/>
<wire x1="10.16" y1="-20.32" x2="-10.16" y2="-20.32" width="0.254" layer="94"/>
<wire x1="-10.16" y1="-20.32" x2="-10.16" y2="20.32" width="0.254" layer="94"/>
<text x="-10.16" y="21.59" size="1.778" layer="95">&gt;NAME</text>
<text x="-10.16" y="-22.86" size="1.524" layer="96">&gt;VALUE</text>
<pin name="EN" x="-15.24" y="17.78" length="middle" direction="pas"/><pin name="VP" x="-15.24" y="15.24" length="middle" direction="pas"/><pin name="VN" x="-15.24" y="12.7" length="middle" direction="pas"/><pin name="D34" x="-15.24" y="10.16" length="middle" direction="pas"/><pin name="D35" x="-15.24" y="7.62" length="middle" direction="pas"/><pin name="D32" x="-15.24" y="5.08" length="middle" direction="pas"/><pin name="D33" x="-15.24" y="2.54" length="middle" direction="pas"/><pin name="D25" x="-15.24" y="0.0" length="middle" direction="pas"/><pin name="D26" x="-15.24" y="-2.54" length="middle" direction="pas"/><pin name="D27" x="-15.24" y="-5.08" length="middle" direction="pas"/><pin name="D14" x="-15.24" y="-7.62" length="middle" direction="pas"/><pin name="D12" x="-15.24" y="-10.16" length="middle" direction="pas"/><pin name="D13" x="-15.24" y="-12.7" length="middle" direction="pas"/><pin name="GND1" x="-15.24" y="-15.24" length="middle" direction="pas"/><pin name="VIN" x="-15.24" y="-17.78" length="middle" direction="pas"/><pin name="3V3" x="15.24" y="17.78" length="middle" direction="pas" rot="R180"/><pin name="GND2" x="15.24" y="15.24" length="middle" direction="pas" rot="R180"/><pin name="D15" x="15.24" y="12.7" length="middle" direction="pas" rot="R180"/><pin name="D2" x="15.24" y="10.16" length="middle" direction="pas" rot="R180"/><pin name="D4" x="15.24" y="7.62" length="middle" direction="pas" rot="R180"/><pin name="RX2" x="15.24" y="5.08" length="middle" direction="pas" rot="R180"/><pin name="TX2" x="15.24" y="2.54" length="middle" direction="pas" rot="R180"/><pin name="D5" x="15.24" y="0.0" length="middle" direction="pas" rot="R180"/><pin name="D18" x="15.24" y="-2.54" length="middle" direction="pas" rot="R180"/><pin name="D19" x="15.24" y="-5.08" length="middle" direction="pas" rot="R180"/><pin name="D21" x="15.24" y="-7.62" length="middle" direction="pas" rot="R180"/><pin name="RX0" x="15.24" y="-10.16" length="middle" direction="pas" rot="R180"/><pin name="TX0" x="15.24" y="-12.7" length="middle" direction="pas" rot="R180"/><pin name="D22" x="15.24" y="-15.24" length="middle" direction="pas" rot="R180"/><pin name="D23" x="15.24" y="-17.78" length="middle" direction="pas" rot="R180"/>
</symbol><symbol name="ADS1115_SYM">
<wire x1="-7.62" y1="13.97" x2="7.62" y2="13.97" width="0.254" layer="94"/>
<wire x1="7.62" y1="13.97" x2="7.62" y2="-13.97" width="0.254" layer="94"/>
<wire x1="7.62" y1="-13.97" x2="-7.62" y2="-13.97" width="0.254" layer="94"/>
<wire x1="-7.62" y1="-13.97" x2="-7.62" y2="13.97" width="0.254" layer="94"/>
<text x="-7.62" y="15.24" size="1.778" layer="95">&gt;NAME</text>
<text x="-7.62" y="-16.51" size="1.524" layer="96">&gt;VALUE</text>
<pin name="VDD" x="-12.7" y="11.43" length="middle" direction="pas"/><pin name="GND" x="-12.7" y="8.89" length="middle" direction="pas"/><pin name="SCL" x="-12.7" y="6.35" length="middle" direction="pas"/><pin name="SDA" x="-12.7" y="3.81" length="middle" direction="pas"/><pin name="ADDR" x="-12.7" y="1.27" length="middle" direction="pas"/><pin name="ALRT" x="-12.7" y="-1.27" length="middle" direction="pas"/><pin name="A0" x="-12.7" y="-3.81" length="middle" direction="pas"/><pin name="A1" x="-12.7" y="-6.35" length="middle" direction="pas"/><pin name="A2" x="-12.7" y="-8.89" length="middle" direction="pas"/><pin name="A3" x="-12.7" y="-11.43" length="middle" direction="pas"/>
</symbol><symbol name="ACS712_SYM">
<wire x1="-7.62" y1="5.08" x2="7.62" y2="5.08" width="0.254" layer="94"/>
<wire x1="7.62" y1="5.08" x2="7.62" y2="-5.08" width="0.254" layer="94"/>
<wire x1="7.62" y1="-5.08" x2="-7.62" y2="-5.08" width="0.254" layer="94"/>
<wire x1="-7.62" y1="-5.08" x2="-7.62" y2="5.08" width="0.254" layer="94"/>
<text x="-7.62" y="6.35" size="1.778" layer="95">&gt;NAME</text>
<text x="-7.62" y="-7.62" size="1.524" layer="96">&gt;VALUE</text>
<pin name="VCC" x="-12.7" y="2.54" length="middle" direction="pas"/><pin name="OUT" x="-12.7" y="0.0" length="middle" direction="pas"/><pin name="GND" x="-12.7" y="-2.54" length="middle" direction="pas"/><pin name="IP_POS" x="12.7" y="2.54" length="middle" direction="pas" rot="R180"/><pin name="IP_NEG" x="12.7" y="0.0" length="middle" direction="pas" rot="R180"/>
</symbol><symbol name="LM2596_SYM">
<wire x1="-7.62" y1="3.81" x2="7.62" y2="3.81" width="0.254" layer="94"/>
<wire x1="7.62" y1="3.81" x2="7.62" y2="-3.81" width="0.254" layer="94"/>
<wire x1="7.62" y1="-3.81" x2="-7.62" y2="-3.81" width="0.254" layer="94"/>
<wire x1="-7.62" y1="-3.81" x2="-7.62" y2="3.81" width="0.254" layer="94"/>
<text x="-7.62" y="5.08" size="1.778" layer="95">&gt;NAME</text>
<text x="-7.62" y="-6.35" size="1.524" layer="96">&gt;VALUE</text>
<pin name="IN_POS" x="-12.7" y="1.27" length="middle" direction="pas"/><pin name="IN_NEG" x="-12.7" y="-1.27" length="middle" direction="pas"/><pin name="OUT_POS" x="12.7" y="1.27" length="middle" direction="pas" rot="R180"/><pin name="OUT_NEG" x="12.7" y="-1.27" length="middle" direction="pas" rot="R180"/>
</symbol><symbol name="CONN_2P_SYM">
<wire x1="-3.81" y1="3.81" x2="3.81" y2="3.81" width="0.254" layer="94"/>
<wire x1="3.81" y1="3.81" x2="3.81" y2="-3.81" width="0.254" layer="94"/>
<wire x1="3.81" y1="-3.81" x2="-3.81" y2="-3.81" width="0.254" layer="94"/>
<wire x1="-3.81" y1="-3.81" x2="-3.81" y2="3.81" width="0.254" layer="94"/>
<text x="-3.81" y="5.08" size="1.778" layer="95">&gt;NAME</text>
<text x="-3.81" y="-6.35" size="1.524" layer="96">&gt;VALUE</text>
<pin name="1" x="-8.89" y="1.27" length="middle" direction="pas"/><pin name="2" x="-8.89" y="-1.27" length="middle" direction="pas"/>
</symbol><symbol name="CONN_4P_SYM">
<wire x1="-3.81" y1="6.35" x2="3.81" y2="6.35" width="0.254" layer="94"/>
<wire x1="3.81" y1="6.35" x2="3.81" y2="-6.35" width="0.254" layer="94"/>
<wire x1="3.81" y1="-6.35" x2="-3.81" y2="-6.35" width="0.254" layer="94"/>
<wire x1="-3.81" y1="-6.35" x2="-3.81" y2="6.35" width="0.254" layer="94"/>
<text x="-3.81" y="7.62" size="1.778" layer="95">&gt;NAME</text>
<text x="-3.81" y="-8.89" size="1.524" layer="96">&gt;VALUE</text>
<pin name="1" x="-8.89" y="3.81" length="middle" direction="pas"/><pin name="2" x="-8.89" y="1.27" length="middle" direction="pas"/><pin name="3" x="-8.89" y="-1.27" length="middle" direction="pas"/><pin name="4" x="-8.89" y="-3.81" length="middle" direction="pas"/>
</symbol><symbol name="CONN_3P_SYM">
<wire x1="-3.81" y1="5.08" x2="3.81" y2="5.08" width="0.254" layer="94"/>
<wire x1="3.81" y1="5.08" x2="3.81" y2="-5.08" width="0.254" layer="94"/>
<wire x1="3.81" y1="-5.08" x2="-3.81" y2="-5.08" width="0.254" layer="94"/>
<wire x1="-3.81" y1="-5.08" x2="-3.81" y2="5.08" width="0.254" layer="94"/>
<text x="-3.81" y="6.35" size="1.778" layer="95">&gt;NAME</text>
<text x="-3.81" y="-7.62" size="1.524" layer="96">&gt;VALUE</text>
<pin name="1" x="-8.89" y="2.54" length="middle" direction="pas"/><pin name="2" x="-8.89" y="0.0" length="middle" direction="pas"/><pin name="3" x="-8.89" y="-2.54" length="middle" direction="pas"/>
</symbol><symbol name="RES_SYM">
<wire x1="-3.81" y1="2.54" x2="3.81" y2="2.54" width="0.254" layer="94"/>
<wire x1="3.81" y1="2.54" x2="3.81" y2="-2.54" width="0.254" layer="94"/>
<wire x1="3.81" y1="-2.54" x2="-3.81" y2="-2.54" width="0.254" layer="94"/>
<wire x1="-3.81" y1="-2.54" x2="-3.81" y2="2.54" width="0.254" layer="94"/>
<text x="-3.81" y="3.81" size="1.778" layer="95">&gt;NAME</text>
<text x="-3.81" y="-5.08" size="1.524" layer="96">&gt;VALUE</text>
<pin name="1" x="-8.89" y="0.0" length="middle" direction="pas"/><pin name="2" x="8.89" y="0.0" length="middle" direction="pas" rot="R180"/>
</symbol><symbol name="CAP_SYM">
<wire x1="-3.81" y1="2.54" x2="3.81" y2="2.54" width="0.254" layer="94"/>
<wire x1="3.81" y1="2.54" x2="3.81" y2="-2.54" width="0.254" layer="94"/>
<wire x1="3.81" y1="-2.54" x2="-3.81" y2="-2.54" width="0.254" layer="94"/>
<wire x1="-3.81" y1="-2.54" x2="-3.81" y2="2.54" width="0.254" layer="94"/>
<text x="-3.81" y="3.81" size="1.778" layer="95">&gt;NAME</text>
<text x="-3.81" y="-5.08" size="1.524" layer="96">&gt;VALUE</text>
<pin name="POS" x="-8.89" y="0.0" length="middle" direction="pas"/><pin name="NEG" x="8.89" y="0.0" length="middle" direction="pas" rot="R180"/>
</symbol>
</symbols>
<devicesets>
<deviceset name="ESP32_30P_25MM" prefix="U">
<gates>
<gate name="G$1" symbol="ESP32_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="ESP32_30P_25MM">
<connects>
<connect gate="G$1" pin="EN" pad="EN"/>
<connect gate="G$1" pin="VP" pad="VP"/>
<connect gate="G$1" pin="VN" pad="VN"/>
<connect gate="G$1" pin="D34" pad="D34"/>
<connect gate="G$1" pin="D35" pad="D35"/>
<connect gate="G$1" pin="D32" pad="D32"/>
<connect gate="G$1" pin="D33" pad="D33"/>
<connect gate="G$1" pin="D25" pad="D25"/>
<connect gate="G$1" pin="D26" pad="D26"/>
<connect gate="G$1" pin="D27" pad="D27"/>
<connect gate="G$1" pin="D14" pad="D14"/>
<connect gate="G$1" pin="D12" pad="D12"/>
<connect gate="G$1" pin="D13" pad="D13"/>
<connect gate="G$1" pin="GND1" pad="GND1"/>
<connect gate="G$1" pin="VIN" pad="VIN"/>
<connect gate="G$1" pin="D23" pad="D23"/>
<connect gate="G$1" pin="D22" pad="D22"/>
<connect gate="G$1" pin="TX0" pad="TX0"/>
<connect gate="G$1" pin="RX0" pad="RX0"/>
<connect gate="G$1" pin="D21" pad="D21"/>
<connect gate="G$1" pin="D19" pad="D19"/>
<connect gate="G$1" pin="D18" pad="D18"/>
<connect gate="G$1" pin="D5" pad="D5"/>
<connect gate="G$1" pin="TX2" pad="TX2"/>
<connect gate="G$1" pin="RX2" pad="RX2"/>
<connect gate="G$1" pin="D4" pad="D4"/>
<connect gate="G$1" pin="D2" pad="D2"/>
<connect gate="G$1" pin="D15" pad="D15"/>
<connect gate="G$1" pin="GND2" pad="GND2"/>
<connect gate="G$1" pin="3V3" pad="3V3"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="ADS1115_MODULE" prefix="U">
<gates>
<gate name="G$1" symbol="ADS1115_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="ADS1115_MODULE">
<connects>
<connect gate="G$1" pin="VDD" pad="VDD"/>
<connect gate="G$1" pin="GND" pad="GND"/>
<connect gate="G$1" pin="SCL" pad="SCL"/>
<connect gate="G$1" pin="SDA" pad="SDA"/>
<connect gate="G$1" pin="ADDR" pad="ADDR"/>
<connect gate="G$1" pin="ALRT" pad="ALRT"/>
<connect gate="G$1" pin="A0" pad="A0"/>
<connect gate="G$1" pin="A1" pad="A1"/>
<connect gate="G$1" pin="A2" pad="A2"/>
<connect gate="G$1" pin="A3" pad="A3"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="ACS712_MODULE" prefix="U">
<gates>
<gate name="G$1" symbol="ACS712_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="ACS712_MODULE">
<connects>
<connect gate="G$1" pin="VCC" pad="VCC"/>
<connect gate="G$1" pin="OUT" pad="OUT"/>
<connect gate="G$1" pin="GND" pad="GND"/>
<connect gate="G$1" pin="IP_POS" pad="IP_POS"/>
<connect gate="G$1" pin="IP_NEG" pad="IP_NEG"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="LM2596_MODULE" prefix="U">
<gates>
<gate name="G$1" symbol="LM2596_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="LM2596_MODULE">
<connects>
<connect gate="G$1" pin="IN_POS" pad="IN_POS"/>
<connect gate="G$1" pin="IN_NEG" pad="IN_NEG"/>
<connect gate="G$1" pin="OUT_POS" pad="OUT_POS"/>
<connect gate="G$1" pin="OUT_NEG" pad="OUT_NEG"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="KF301_2P" prefix="J">
<gates>
<gate name="G$1" symbol="CONN_2P_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="KF301_2P">
<connects>
<connect gate="G$1" pin="1" pad="1"/>
<connect gate="G$1" pin="2" pad="2"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="JST_XH_4P" prefix="J">
<gates>
<gate name="G$1" symbol="CONN_4P_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="JST_XH_4P">
<connects>
<connect gate="G$1" pin="1" pad="1"/>
<connect gate="G$1" pin="2" pad="2"/>
<connect gate="G$1" pin="3" pad="3"/>
<connect gate="G$1" pin="4" pad="4"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="JST_XH_3P" prefix="J">
<gates>
<gate name="G$1" symbol="CONN_3P_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="JST_XH_3P">
<connects>
<connect gate="G$1" pin="1" pad="1"/>
<connect gate="G$1" pin="2" pad="2"/>
<connect gate="G$1" pin="3" pad="3"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="AXIAL_RES" prefix="R">
<gates>
<gate name="G$1" symbol="RES_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="AXIAL_RES">
<connects>
<connect gate="G$1" pin="1" pad="1"/>
<connect gate="G$1" pin="2" pad="2"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset><deviceset name="CAP_ELEC" prefix="C">
<gates>
<gate name="G$1" symbol="CAP_SYM" x="0" y="0"/>
</gates>
<devices>
<device name="" package="CAP_ELEC">
<connects>
<connect gate="G$1" pin="POS" pad="POS"/>
<connect gate="G$1" pin="NEG" pad="NEG"/>
</connects>
<technologies>
<technology name=""/>
</technologies>
</device>
</devices>
</deviceset>
</devicesets>
</library>
</libraries>
<attributes/>
<variantdefs/>
<classes>
<class number="0" name="default" width="0" drill="0">
<clearance class="0" value="0"/>
</class>
</classes>
<parts>
<part name="U1" library="AgriPulseLib" deviceset="ESP32_30P_25MM" device="" value="ESP32_30P"/>
<part name="U2" library="AgriPulseLib" deviceset="ADS1115_MODULE" device="" value="ADS1115_16BIT"/>
<part name="U3" library="AgriPulseLib" deviceset="ACS712_MODULE" device="" value="ACS712_20A"/>
<part name="U4" library="AgriPulseLib" deviceset="LM2596_MODULE" device="" value="LM2596_5V"/>
<part name="R1" library="AgriPulseLib" deviceset="AXIAL_RES" device="" value="4.7k"/>
<part name="R2" library="AgriPulseLib" deviceset="AXIAL_RES" device="" value="10k"/>
<part name="R3" library="AgriPulseLib" deviceset="AXIAL_RES" device="" value="10k"/>
<part name="C1" library="AgriPulseLib" deviceset="CAP_ELEC" device="" value="100uF"/>
<part name="J1" library="AgriPulseLib" deviceset="KF301_2P" device="" value="12V_IN"/>
<part name="J2" library="AgriPulseLib" deviceset="KF301_2P" device="" value="PUMP_OUT"/>
<part name="J3" library="AgriPulseLib" deviceset="JST_XH_4P" device="" value="VIB1_0x53"/>
<part name="J4" library="AgriPulseLib" deviceset="JST_XH_4P" device="" value="VIB2_0x1D"/>
<part name="J5" library="AgriPulseLib" deviceset="JST_XH_3P" device="" value="TEMP_DS18B20"/>
<part name="J6" library="AgriPulseLib" deviceset="JST_XH_3P" device="" value="FLOW_YFS201"/>
</parts>
<sheets>
<sheet>
<plain>
<text x="25.4" y="135.0" size="3.81" layer="94">AgriPulse IoT Edge Controller v1.0 - Schematic (Draft Standard Sizes)</text>
</plain>
<instances>
<instance part="U1" gate="G$1" x="76.2" y="88.9"/>
<instance part="U2" gate="G$1" x="139.7" y="101.6"/>
<instance part="U3" gate="G$1" x="190.5" y="101.6"/>
<instance part="U4" gate="G$1" x="241.3" y="101.6"/>
<instance part="R1" gate="G$1" x="139.7" y="63.5"/>
<instance part="R2" gate="G$1" x="177.8" y="63.5"/>
<instance part="R3" gate="G$1" x="215.9" y="63.5"/>
<instance part="C1" gate="G$1" x="241.3" y="63.5"/>
<instance part="J1" gate="G$1" x="38.1" y="25.4"/>
<instance part="J2" gate="G$1" x="76.2" y="25.4"/>
<instance part="J3" gate="G$1" x="114.3" y="25.4"/>
<instance part="J4" gate="G$1" x="152.4" y="25.4"/>
<instance part="J5" gate="G$1" x="190.5" y="25.4"/>
<instance part="J6" gate="G$1" x="228.6" y="25.4"/>
</instances>
<busses/>
<nets>
<net name="ACS_OUT" class="0">
<segment>
<pinref part="U3" gate="G$1" pin="OUT"/>
<wire x1="177.8" y1="101.6" x2="175.26" y2="101.6" width="0.1524" layer="91"/>
<label x="175.26" y="101.6" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="A0"/>
<wire x1="127.0" y1="97.79" x2="124.46" y2="97.79" width="0.1524" layer="91"/>
<label x="124.46" y="97.79" size="1.27" layer="95"/>
</segment>
</net>
<net name="TEMP_DATA" class="0">
<segment>
<pinref part="U1" gate="G$1" pin="D4"/>
<wire x1="91.44" y1="96.52" x2="93.98" y2="96.52" width="0.1524" layer="91"/>
<label x="93.98" y="96.52" size="1.27" layer="95"/>
</segment><segment>
<pinref part="R1" gate="G$1" pin="2"/>
<wire x1="148.59" y1="63.5" x2="151.13" y2="63.5" width="0.1524" layer="91"/>
<label x="151.13" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J5" gate="G$1" pin="2"/>
<wire x1="181.61" y1="25.4" x2="179.07" y2="25.4" width="0.1524" layer="91"/>
<label x="179.07" y="25.4" size="1.27" layer="95"/>
</segment>
</net>
<net name="I2C_SDA" class="0">
<segment>
<pinref part="U1" gate="G$1" pin="D21"/>
<wire x1="91.44" y1="81.28" x2="93.98" y2="81.28" width="0.1524" layer="91"/>
<label x="93.98" y="81.28" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="SDA"/>
<wire x1="127.0" y1="105.41" x2="124.46" y2="105.41" width="0.1524" layer="91"/>
<label x="124.46" y="105.41" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J3" gate="G$1" pin="3"/>
<wire x1="105.41" y1="24.13" x2="102.87" y2="24.13" width="0.1524" layer="91"/>
<label x="102.87" y="24.13" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J4" gate="G$1" pin="3"/>
<wire x1="143.51" y1="24.13" x2="140.97" y2="24.13" width="0.1524" layer="91"/>
<label x="140.97" y="24.13" size="1.27" layer="95"/>
</segment>
</net>
<net name="I2C_SCL" class="0">
<segment>
<pinref part="U1" gate="G$1" pin="D22"/>
<wire x1="91.44" y1="73.66" x2="93.98" y2="73.66" width="0.1524" layer="91"/>
<label x="93.98" y="73.66" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="SCL"/>
<wire x1="127.0" y1="107.95" x2="124.46" y2="107.95" width="0.1524" layer="91"/>
<label x="124.46" y="107.95" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J3" gate="G$1" pin="4"/>
<wire x1="105.41" y1="21.59" x2="102.87" y2="21.59" width="0.1524" layer="91"/>
<label x="102.87" y="21.59" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J4" gate="G$1" pin="4"/>
<wire x1="143.51" y1="21.59" x2="140.97" y2="21.59" width="0.1524" layer="91"/>
<label x="140.97" y="21.59" size="1.27" layer="95"/>
</segment>
</net>
<net name="FLOW_PULSE_5V" class="0">
<segment>
<pinref part="J6" gate="G$1" pin="2"/>
<wire x1="219.71" y1="25.4" x2="217.17" y2="25.4" width="0.1524" layer="91"/>
<label x="217.17" y="25.4" size="1.27" layer="95"/>
</segment><segment>
<pinref part="R2" gate="G$1" pin="1"/>
<wire x1="168.91" y1="63.5" x2="166.37" y2="63.5" width="0.1524" layer="91"/>
<label x="166.37" y="63.5" size="1.27" layer="95"/>
</segment>
</net>
<net name="FLOW_PULSE_3V3" class="0">
<segment>
<pinref part="R2" gate="G$1" pin="2"/>
<wire x1="186.69" y1="63.5" x2="189.23" y2="63.5" width="0.1524" layer="91"/>
<label x="189.23" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="R3" gate="G$1" pin="1"/>
<wire x1="207.01" y1="63.5" x2="204.47" y2="63.5" width="0.1524" layer="91"/>
<label x="204.47" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U1" gate="G$1" pin="D34"/>
<wire x1="60.96" y1="99.06" x2="58.42" y2="99.06" width="0.1524" layer="91"/>
<label x="58.42" y="99.06" size="1.27" layer="95"/>
</segment>
</net>
<net name="+3V3" class="0">
<segment>
<pinref part="U1" gate="G$1" pin="3V3"/>
<wire x1="91.44" y1="106.68" x2="93.98" y2="106.68" width="0.1524" layer="91"/>
<label x="93.98" y="106.68" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="VDD"/>
<wire x1="127.0" y1="113.03" x2="124.46" y2="113.03" width="0.1524" layer="91"/>
<label x="124.46" y="113.03" size="1.27" layer="95"/>
</segment><segment>
<pinref part="R1" gate="G$1" pin="1"/>
<wire x1="130.81" y1="63.5" x2="128.27" y2="63.5" width="0.1524" layer="91"/>
<label x="128.27" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J3" gate="G$1" pin="1"/>
<wire x1="105.41" y1="29.21" x2="102.87" y2="29.21" width="0.1524" layer="91"/>
<label x="102.87" y="29.21" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J4" gate="G$1" pin="1"/>
<wire x1="143.51" y1="29.21" x2="140.97" y2="29.21" width="0.1524" layer="91"/>
<label x="140.97" y="29.21" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J5" gate="G$1" pin="1"/>
<wire x1="181.61" y1="27.94" x2="179.07" y2="27.94" width="0.1524" layer="91"/>
<label x="179.07" y="27.94" size="1.27" layer="95"/>
</segment>
</net>
<net name="+5V" class="0">
<segment>
<pinref part="U4" gate="G$1" pin="OUT_POS"/>
<wire x1="254.0" y1="102.87" x2="256.54" y2="102.87" width="0.1524" layer="91"/>
<label x="256.54" y="102.87" size="1.27" layer="95"/>
</segment><segment>
<pinref part="C1" gate="G$1" pin="POS"/>
<wire x1="232.41" y1="63.5" x2="229.87" y2="63.5" width="0.1524" layer="91"/>
<label x="229.87" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U1" gate="G$1" pin="VIN"/>
<wire x1="60.96" y1="71.12" x2="58.42" y2="71.12" width="0.1524" layer="91"/>
<label x="58.42" y="71.12" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U3" gate="G$1" pin="VCC"/>
<wire x1="177.8" y1="104.14" x2="175.26" y2="104.14" width="0.1524" layer="91"/>
<label x="175.26" y="104.14" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J6" gate="G$1" pin="1"/>
<wire x1="219.71" y1="27.94" x2="217.17" y2="27.94" width="0.1524" layer="91"/>
<label x="217.17" y="27.94" size="1.27" layer="95"/>
</segment>
</net>
<net name="PUMP_PLUS" class="0">
<segment>
<pinref part="U3" gate="G$1" pin="IP_NEG"/>
<wire x1="203.2" y1="101.6" x2="205.74" y2="101.6" width="0.1524" layer="91"/>
<label x="205.74" y="101.6" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J2" gate="G$1" pin="1"/>
<wire x1="67.31" y1="26.67" x2="64.77" y2="26.67" width="0.1524" layer="91"/>
<label x="64.77" y="26.67" size="1.27" layer="95"/>
</segment>
</net>
<net name="+12V" class="0">
<segment>
<pinref part="J1" gate="G$1" pin="1"/>
<wire x1="29.21" y1="26.67" x2="26.67" y2="26.67" width="0.1524" layer="91"/>
<label x="26.67" y="26.67" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U4" gate="G$1" pin="IN_POS"/>
<wire x1="228.6" y1="102.87" x2="226.06" y2="102.87" width="0.1524" layer="91"/>
<label x="226.06" y="102.87" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U3" gate="G$1" pin="IP_POS"/>
<wire x1="203.2" y1="104.14" x2="205.74" y2="104.14" width="0.1524" layer="91"/>
<label x="205.74" y="104.14" size="1.27" layer="95"/>
</segment>
</net>
<net name="GND" class="0">
<segment>
<pinref part="J1" gate="G$1" pin="2"/>
<wire x1="29.21" y1="24.13" x2="26.67" y2="24.13" width="0.1524" layer="91"/>
<label x="26.67" y="24.13" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J2" gate="G$1" pin="2"/>
<wire x1="67.31" y1="24.13" x2="64.77" y2="24.13" width="0.1524" layer="91"/>
<label x="64.77" y="24.13" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J3" gate="G$1" pin="2"/>
<wire x1="105.41" y1="26.67" x2="102.87" y2="26.67" width="0.1524" layer="91"/>
<label x="102.87" y="26.67" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J4" gate="G$1" pin="2"/>
<wire x1="143.51" y1="26.67" x2="140.97" y2="26.67" width="0.1524" layer="91"/>
<label x="140.97" y="26.67" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J5" gate="G$1" pin="3"/>
<wire x1="181.61" y1="22.86" x2="179.07" y2="22.86" width="0.1524" layer="91"/>
<label x="179.07" y="22.86" size="1.27" layer="95"/>
</segment><segment>
<pinref part="J6" gate="G$1" pin="3"/>
<wire x1="219.71" y1="22.86" x2="217.17" y2="22.86" width="0.1524" layer="91"/>
<label x="217.17" y="22.86" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U1" gate="G$1" pin="GND1"/>
<wire x1="60.96" y1="73.66" x2="58.42" y2="73.66" width="0.1524" layer="91"/>
<label x="58.42" y="73.66" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U1" gate="G$1" pin="GND2"/>
<wire x1="91.44" y1="104.14" x2="93.98" y2="104.14" width="0.1524" layer="91"/>
<label x="93.98" y="104.14" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="GND"/>
<wire x1="127.0" y1="110.49" x2="124.46" y2="110.49" width="0.1524" layer="91"/>
<label x="124.46" y="110.49" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U2" gate="G$1" pin="ADDR"/>
<wire x1="127.0" y1="102.87" x2="124.46" y2="102.87" width="0.1524" layer="91"/>
<label x="124.46" y="102.87" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U3" gate="G$1" pin="GND"/>
<wire x1="177.8" y1="99.06" x2="175.26" y2="99.06" width="0.1524" layer="91"/>
<label x="175.26" y="99.06" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U4" gate="G$1" pin="IN_NEG"/>
<wire x1="228.6" y1="100.33" x2="226.06" y2="100.33" width="0.1524" layer="91"/>
<label x="226.06" y="100.33" size="1.27" layer="95"/>
</segment><segment>
<pinref part="U4" gate="G$1" pin="OUT_NEG"/>
<wire x1="254.0" y1="100.33" x2="256.54" y2="100.33" width="0.1524" layer="91"/>
<label x="256.54" y="100.33" size="1.27" layer="95"/>
</segment><segment>
<pinref part="C1" gate="G$1" pin="NEG"/>
<wire x1="250.19" y1="63.5" x2="252.73" y2="63.5" width="0.1524" layer="91"/>
<label x="252.73" y="63.5" size="1.27" layer="95"/>
</segment><segment>
<pinref part="R3" gate="G$1" pin="2"/>
<wire x1="224.79" y1="63.5" x2="227.33" y2="63.5" width="0.1524" layer="91"/>
<label x="227.33" y="63.5" size="1.27" layer="95"/>
</segment>
</net>
</nets>
</sheet>
</sheets>
</schematic>
</drawing>
</eagle>
