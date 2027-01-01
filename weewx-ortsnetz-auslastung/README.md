# Uploader to Ortsnetz-Auslastung for WeeWX
Uploader for the Ortsnetzauslastung project

## Prerequisites

You need a WeeWX services that fetches data from your PV system. Refer to
the documentation of that service for the names of the observation types
of grid voltages and grid frequency.

Examples for such services are:
* [weewx-photovoltaics](https://github.com/roe-dl/weewx-photovoltaics)
* [weewx-snmp](https://github.com/roe-dl/weewx-snmp)
* [WeeWX-MQTTSubscribe](https://github.com/weewx-mqtt/subscribe)

## Installation instructions

1) clone the repository

   ```shell
   git clone https://github.com/thomaslehmann1234/datenerfassung-ortsnetz-auslastung
   ```

2) run the installer

   WeeWX up to version 4.X

   ```shell
   sudo wee_extension --install ~/datenerfassung-ortsnetz-auslastung/weewx-ortsnetz-auslastung
   ```

   WeeWX from version 5.0 on and WeeWX packet installation

   ```shell
   sudo weectl extension install ~/datenerfassung-ortsnetz-auslastung/weewx-ortsnetz-auslastung
   ```

   WeeWX from version 5.0 on and WeeWX pip installation into an virtual environment

   ```shell
   source ~/weewx-venv/bin/activate
   weectl extension install ~/datenerfassung-ortsnetz-auslastung/weewx-ortsnetz-auslastung
   ```
   
3) edit configuration in `weewx.conf`

   Add the name of the measuring device to the key `smartmeter_model`

5) restart weewx

   for SysVinit systems:

   ```shell
   sudo /etc/init.d/weewx stop
   sudo /etc/init.d/weewx start
   ```

   for systemd systems:

   ```shell
   sudo systemctl stop weewx
   sudo systemctl start weewx
   ```

## Configuration instructions

The configuration section in `weewx.conf` looks like this:

```
[StdRESTful]
    ...
    [[Ortsnetz-Auslastung]]
        # enable or disable the uploader
        enable = true
        # dry run (skip the upload)
        skip_upload = false
        # minimum interval between uploads in seconds (at least 300)
        post_interval = 300
        # log data to send
        log_url = false
        # name of the measuring device
        smartmeter_model = replace_me
        # software (optional, default "WeeWX X.X.X, uploader X.X")
        #integration_version = replace_me
        # observation types to get the grid measurements from
        # (optional. What follows, are the defaults)
        l1_v = pmGridVoltageL1
        l2_v = pmGridVoltageL2
        l3_v = pmGridVoltageL3
        grid_frequency_hz = gridFrequency
        plant_capacity_kwp = installedPVPeakPower
        # name of the observation type to get a forecast form
        # (optional, default no value)
        #pv_forecast_kwh = replace_me
        # additional optional data
        battery_soc_percent = emsBatteryCharge
        emergency_power_active = epIslandDur
        grid_power_w = emsGridPower
        power_factor = none
        apparent_power_va = none
        l1_a = none
        l2_a = none
        l3_a = none
        battery_capacity = installedBatteryCapacity

...
[Engine]
    [[Services]]
        ...
        restful_services = ..., user.ortsnetzauslastunguploader.RESTful
```

* `enable`: Switch the uploader on and off. Optional. Default is on.
* `skip_upload`: If set to `true` run in dry run mode. Calculate data
  but do not upload them.
* `post_interval`: Minimum interval between uploads in seconds. Default is
  300; smaller values are limited to 300. The uploader runs on archive events,
  so a longer archive interval also means less frequent uploads.
* `log_url`: If set to `true` log data to send on syslog.
* `smartmeter_model`: Set it to the name of the measuring device that
  measures the grid voltages. `replace_me` is not sent.
* `integration_version`: Normally you do **not** need this key. The 
  default is enough. Set it only, if you really know what you do.
* `plant_capacity_kwp`: Set it to the name of the observation type that
  provides the nominal power of the PV system or set it to the value
  of the nominal power of the PV system in kWp (kilowatt peak).
* `battery_capacity`: Set it ot the name of the observation type that
  provides the nominal capacity of the battery or set it to the value
  of the nominal capacity of the battery in kWh (kilowatt-hours), up
  to 150.
* `l1_v`, `l2_v`, `l3_v`: Names of the observation types of the grid
  voltages. Mandatory. If you have a one phase system, set `l2_v` and 
  `l3_v` to `none`. A phase without a valid reading, for example 0 V,
  is sent as `-1`, and a warning is logged.
* `grid_frequency_hz`: Name of the observation type of the grid
  frequency. Optional. Set to `none` if your measuring device does not
  provide the frequency.
* `pv_forecast_kwh`: Name of the observation type that provides a 
  forecast of the daily earnings. Optional. Default is not provided.
  It is sent only if `plant_capacity_kwp` is known and the forecast is
  not more than 10 kWh per kWp.
* `emergency_power_active`: Name of the observation type that provides
  the information whether island mode (emergency power mode) is effective or not. 
  If the reading is a number, 0.0 means `false`, other than 0.0 means `true`.
  If `emergency_power_active` is set to `none` or missing, the field
  is not sent. In case of an E3/DC inverter, `epIslandDur` is the
  observation type to use.

One value out of range would cause the API to reject the whole measurement.
That's why such an optional value is left out and a warning is logged. The
limits are described in [API.md](../API.md).

## Privacy

While grid voltages and grid frequency are not personally linked to you,
values like grid power, phase currents, and SOC are. You have to trust
the project maintainers that they do not misuse or sell this data. If
you do not want to send the additional values for privacy reasons,
set them to `none` like in `grid_power_w = none`. They are omitted then.

## Tests

With WeeWX installed, run from the repository root:

```shell
python -m unittest discover -s weewx-ortsnetz-auslastung -p 'test_*.py'
```

The tests check dry-run behavior, the minimum upload interval, the data to
send, and the handling of rejected uploads without making network requests.

## Links

Project websites of the Ortsnetz-Auslastung project:
* https://www.ortsnetz-auslastung.de/
* https://github.com/thomaslehmann1234/datenerfassung-ortsnetz-auslastung

WeeWX:
* [weather software WeeWX](https://weewx.com)
* [fetch data from E3/DC or Hoymiles converters](https://github.com/roe-dl/weewx-photovoltaics)
