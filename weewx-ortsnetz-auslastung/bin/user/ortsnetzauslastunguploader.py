#!/usr/bin/python3
# Uploader for ortsnetz-auslastung.de
# Copyright (C) 2026 Johanna Karen Rödenbeck

"""

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <https://www.gnu.org/licenses/>.

"""

"""
    Configuration in weewx.conf:
    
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
            smartmeter_model = ...
            # software (optional, default "WeeWX X.X.X, uploader X.X")
            integration_version = ...
            # observation types to get the grid measurements from
            # (optional. What follows, are the defaults)
            l1_v = pmGridVoltageL1
            l2_v = pmGridVoltageL2
            l3_v = pmGridVoltageL3
            grid_frequency_hz = heataccuMainsFrequency
            plant_capacity_kwp = installedPVPeakPower
            # name of the observation type to get a forecast form
            # (optional, default no value)
            pv_forecast_kwh = ...
   
   Project website:
   https://www.ortsnetz-auslastung.de/
   https://github.com/thomaslehmann1234/datenerfassung-ortsnetz-auslastung
   
   According to the API documentation the response status can be:
   - 202 Accepted
   - 422 Unprocessable Entity
   - 403 Forbidden

"""

import queue
from urllib.parse import urlencode, quote
import json
import sys
import time
import random

import weedb
import weewx
import weewx.manager
import weewx.restx
import weewx.units
from weeutil.weeutil import to_bool, to_int, to_float
import weewx.xtypes
from weeutil.weeutil import TimeSpan
from weewx.restx import FailedPost

VERSION = "0.4"

import weeutil.logger
import logging
log = logging.getLogger('user.ortsnetzauslastunguploader')

def logdbg(msg):
    log.debug(msg)

def loginf(msg):
    log.info(msg)

def logwarn(msg):
    log.warning(msg)

def logerr(msg):
    log.error(msg)

def in_range(name, value, low, high, digits=1):
    """ round the value and return it if the API accepts it, else `None`

        One value out of range causes the API to reject the whole measurement.
    """
    if value is None: return None
    value = round(value,digits)
    # Note: The comparison is `False` for `NaN`, too.
    if low<=value<=high: return value
    logwarn('%s not sent, value %s is out of range' % (name,value))
    return None

class RESTful(weewx.restx.StdRESTful):

    DEFAULT_URL = 'https://www.ortsnetz-auslastung.de/v1/measurements'
    
    def __init__(self, engine, config_dict):
        """ initialize uploader
        """
        super(RESTful, self).__init__(engine, config_dict)
        site_dict = weewx.restx.get_site_dict(config_dict, 'Ortsnetz-Auslastung')
        if site_dict is None:
            return
            
        try:
            site_dict['manager_dict'] = weewx.manager.get_manager_dict_from_config(config_dict, site_dict.get('binding','pv_binding'))
        except weewx.UnknownBinding:
            pass

        try:
            # set the value if it not already exists, only
            site_dict.setdefault('longitude',engine.stn_info.longitude_f)
            site_dict.setdefault('latitude',engine.stn_info.latitude_f)
            site_dict.setdefault('l1_v','pmGridVoltageL1')
            site_dict.setdefault('l2_v','pmGridVoltageL2')
            site_dict.setdefault('l3_v','pmGridVoltageL3')
            site_dict.setdefault('grid_frequency_hz','heataccuMainsFrequency')
            site_dict.setdefault('plant_capacity_kwp','installedPVPeakPower')
            site_dict.setdefault('pv_forecast_kwh',None)
            site_dict.setdefault('smartmeter_model',None)
            site_dict.setdefault('integration_version','WeeWX %s, uploader %s' % (weewx.__version__,VERSION))
            # optional data
            site_dict.setdefault('battery_soc_percent','emsBatteryCharge')
            site_dict.setdefault('grid_power_w','emsGridPower')
            site_dict.setdefault('power_factor',None)
            site_dict.setdefault('apparent_power_va',None)
            site_dict.setdefault('l1_a',None)
            site_dict.setdefault('l2_a',None)
            site_dict.setdefault('l3_a',None)
            site_dict.setdefault('battery_capacity','installedBatteryCapacity')
            site_dict.setdefault('emergency_power_active',None)
        except (ValueError,TypeError,IndexError) as e:
            logerr("longitude latitude %s" % e)

        # queue to pass the archive record to the uploader thread
        self.archive_queue = queue.Queue(5)

        # create and start the uploader thread
        self.archive_thread = RESTThread(self.archive_queue, **site_dict)
        self.archive_thread.start()

        # bind the uploader to the archive event
        self.bind(weewx.NEW_ARCHIVE_RECORD, self.new_archive_record)

    def new_archive_record(self, event):
        """ for every archive record send the data to the thread
        """
        try:
            self.archive_queue.put(event.record,timeout=10)
        except queue.Full:
            logerr('Queue is full. Thread died?')


class RESTThread(weewx.restx.RESTThread):

    def __init__(self, q, longitude, latitude,
                 l1_v, l2_v, l3_v, grid_frequency_hz, 
                 plant_capacity_kwp, pv_forecast_kwh, 
                 smartmeter_model, integration_version,
                 battery_soc_percent='none',
                 grid_power_w='none',
                 power_factor='none',
                 apparent_power_va='none',
                 l1_a='none',l2_a='none',l3_a='none',
                 battery_capacity='none',
                 server_url=RESTful.DEFAULT_URL,
                 skip_upload=False, manager_dict=None,
                 post_interval=300, max_backlog=sys.maxsize, stale=None,
                 log_success=True, log_failure=True,
                 timeout=60, max_tries=3, retry_wait=5,
                 retry_login=3600,
                 retry_ssl=3600,
                 softwaretype="weewx-%s" % weewx.__version__,
                 delay_post=None,
                 log_url=False,
                 emergency_power_active=None):
        """ initialize thread
        """
        # Keep a five-minute minimum even when a shorter interval is configured.
        post_interval = max(300, to_int(post_interval) or 300)
        super(RESTThread, self).__init__(q,
            protocol_name='ortsnetz-auslastung',
                                         manager_dict=manager_dict,
                                          post_interval=post_interval,
                                          max_backlog=max_backlog,
                                          stale=stale,
                                          log_success=log_success,
                                          log_failure=log_failure,
                                          max_tries=max_tries,
                                          timeout=timeout,
                                          retry_wait=retry_wait,
            retry_login=retry_login,
            retry_ssl=retry_ssl,
            softwaretype=softwaretype,
            delay_post=delay_post,
            skip_upload=skip_upload)
        self.formatter=weewx.units.Formatter()
        # where to upload
        self.server_url = server_url
        loginf("Data will be uploaded to %s" % self.server_url)
        # log data to send
        self.log_url = to_bool(log_url)
        # station location
        self.latitude = latitude
        self.longitude = longitude
        # names of the observation types of the values to send
        self.l1_name = l1_v
        self.l2_name = l2_v
        self.l3_name = l3_v
        self.freq_name = grid_frequency_hz
        self.emergency_power_active_name = emergency_power_active
        try:
            # if the value is provided in the configuration
            self.plant_capacity = to_float(plant_capacity_kwp)
        except ValueError:
            # if the value is to be read from the record
            self.plant_capacity = plant_capacity_kwp
        self.forecast_name = pv_forecast_kwh
        try:
            # if the value is provided in the configuration
            self.battery_capacity = to_float(battery_capacity)
        except ValueError:
            # if the value is to be read from the record
            self.battery_capacity = battery_capacity
        # (API field, observation type, unit, minimum, maximum, digits)
        big = sys.float_info.max
        self.fields = [
            ('battery_soc_percent',battery_soc_percent,'percent',0,100,1),
            ('grid_power_w',grid_power_w,'watt',-big,big,1),
            ('power_factor',power_factor,None,0,1,3),
            ('apparent_power_va',apparent_power_va,'watt',0,big,1),
            ('l1_a',l1_a,'amp',0,big,1),
            ('l2_a',l2_a,'amp',0,big,1),
            ('l3_a',l3_a,'amp',0,big,1)
        ]
        # measuring device and software version
        self.smartmeter_model = smartmeter_model
        self.integration_version = integration_version
        # load balancing
        # (`delay_post` is converted to float in the base constructor.)
        self.initial_delay_post = self.delay_post if self.delay_post is not None else 0.0
        loginf("Data will come from %s, %s, %s, and %s" % (l1_v,l2_v,l3_v,grid_frequency_hz))

    def format_url(self, record):
        """ create the url including parameters
           required
           parameters can be added from the record
        """
        if self.log_url:
            loginf('URL: %s' % self.server_url)
        # random delay up to 60 seconds
        self.delay_post = self.initial_delay_post + random.random()*60
        return self.server_url
    
    def get_voltage(self, record, name):
        """ get a grid voltage in Volt, or -1 if there is no valid reading
        """
        volt = None
        if name in record:
            volt = weewx.units.convert(weewx.units.as_value_tuple(record,name),'volt')[0]
        if volt is not None and 0<round(volt,1)<=500:
            return round(volt,1)
        logwarn('no valid grid voltage %s: %s, sending -1' % (name,volt))
        return -1

    def get_post_body(self, record):
        """ put the payload together
        
            required for POST method, not allowed for GET method
        """
        # get the payload
        try:
            # get the grid voltages and convert them to Volt
            l1_v = self.get_voltage(record,self.l1_name)
            grid_ok = l1_v>0.0
            if self.l2_name and self.l2_name.lower()!='none':
                l2_v = self.get_voltage(record,self.l2_name)
                grid_ok = grid_ok and l2_v>0.0
            else:
                l2_v = -1
            if self.l3_name and self.l3_name.lower()!='none':
                l3_v = self.get_voltage(record,self.l3_name)
                grid_ok = grid_ok and l3_v>0.0
            else:
                l3_v = -1
            # mandatory data
            body = {
                'observed_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(record['dateTime'])),
                'latitude': self.latitude,
                'longitude': self.longitude,
                'l1_v': l1_v,
                'l2_v': l2_v,
                'l3_v': l3_v,
            }
            # grid frequency (optional)
            if self.freq_name and self.freq_name.lower()!='none' and self.freq_name in record and grid_ok:
                freq = weewx.units.convert(weewx.units.as_value_tuple(record,self.freq_name),'hertz')[0]
                freq = in_range('grid_frequency_hz',freq,45,55,3)
                if freq is not None:
                    body['grid_frequency_hz'] = freq
            # installed PV power (optional)
            kwp = None
            if self.plant_capacity:
                if isinstance(self.plant_capacity,float):
                    # if the value is provided in the configuration
                    kwp = self.plant_capacity
                elif self.plant_capacity.lower()!='none' and self.plant_capacity in record:
                    # if the value is to be read from the record
                    kwp = weewx.units.convert(weewx.units.as_value_tuple(record,self.plant_capacity),'kilowatt')[0]
                kwp = in_range('plant_capacity_kwp',kwp,0.1,1000)
                if kwp is not None:
                    body['plant_capacity_kwp'] = kwp
            # installed battery capacity (optional)
            if self.battery_capacity:
                if isinstance(self.battery_capacity,float):
                    # if the value is provided in the configuration
                    bat = self.battery_capacity
                elif self.battery_capacity.lower()!='none' and self.battery_capacity in record:
                    # if the value is to be read from the record
                    bat = weewx.units.convert(weewx.units.as_value_tuple(record,self.battery_capacity),'kilowatt_hour')[0]
                else:
                    bat = None
                bat = in_range('battery_capacity',bat,0,150)
                if bat is not None:
                    body['battery_capacity'] = bat
            # forecast (optional, needs the installed PV power)
            if self.forecast_name and self.forecast_name.lower()!='none' and self.forecast_name in record:
                kwh = weewx.units.convert(weewx.units.as_value_tuple(record,self.forecast_name),'kilowatt_hour')[0]
                if kwp is None:
                    logwarn('pv_forecast_kwh not sent, plant_capacity_kwp is unknown')
                else:
                    # The API accepts at most 10 kWh per kWp.
                    kwh = in_range('pv_forecast_kwh',kwh,0,10*kwp)
                    if kwh is not None:
                        body['pv_forecast_kwh'] = kwh
            # emergency_power_active
            # Note: It is important to provide a boolean value here, while
            #       the reading in `record` may be boolean or float.
            if self.emergency_power_active_name and self.emergency_power_active_name.lower()!='none' and self.emergency_power_active_name in record:
                island = record[self.emergency_power_active_name]
                if island is not None and island==island:
                    body['emergency_power_active'] = True if island else False
            # measuring device
            if self.smartmeter_model and self.smartmeter_model!='replace_me':
                body['smartmeter_model'] = self.smartmeter_model
            # software that collects and posts data
            if self.integration_version:
                body['integration_version'] = self.integration_version
            # additional optional data
            for field in self.fields:
                if field[1] and field[1].lower()!='none' and field[1] in record:
                    if field[2]:
                        x = weewx.units.convert(weewx.units.as_value_tuple(record,field[1]),field[2])[0]
                    else:
                        x = record[field[1]]
                    x = in_range(field[0],x,*field[3:])
                    if x is not None:
                        body[field[0]] = x
            # The API does not accept a power factor without apparent power.
            if body.get('apparent_power_va')==0:
                body.pop('power_factor',None)
        except (LookupError, AttributeError, ArithmeticError, ValueError, TypeError) as e:
            raise weewx.restx.FailedPost('invalid data %s' % e)
        # Without any voltage the API accepts the emergency power state, only.
        if max(l1_v,l2_v,l3_v)<0 and 'emergency_power_active' not in body:
            raise weewx.restx.FailedPost('no valid grid voltage')
        # convert to JSON
        try:
            body = json.dumps(body, indent=4)
        except TypeError as e:
            raise weewx.restx.FailedPost('cannot convert to JSON %s' % e)
        # logging
        if self.log_url:
            loginf('grid_ok: %s' % grid_ok)
            loginf(body)
        # return data and MIME type
        return body, 'application/json'

    def handle_exception(self, e, count):
        """ Process exception from the upload

            403 (location blocked) and 422 (invalid data) are final. The same
            data would be rejected again, so do not retry.
        """
        if getattr(e,'code',None) in (403,422):
            raise FailedPost(str(e))
        super(RESTThread, self).handle_exception(e, count)

    def check_response(self, response):
        """ Process response in case of success

            Note: This method is called for status 200 to 299 only. In case
                  of failure, it is not called. A logging message about
                  success or failure is created by the system. It is not
                  required here.
        """
        # Status logging (should always be "202 Accepted" here)
        if self.log_url:
            loginf('Received status: %s %s' % (response.status, response.reason))
        # get the reply, a JSON object
        try:
            reply = json.loads(response.read(512))
        except (ValueError,TypeError) as e:
            # Note: json.JSONDecodeError is a subclass of ValueError
            if self.log_failure:
                logerr('Error decoding reply: %s %s' % (e.__class__.__name__,e))
            return
        # Log the reply in case data logging is requested
        if self.log_url:
            loginf('Received data: %s' % reply)
        # Report if "accepted" or "created" are not `True`
        # (In case the reply does not contain the fields "accepted" and/or
        # "created" we do not know and therefore do not report anything.)
        if not reply.get('accepted',True):
            raise FailedPost('The server received the record successfully but did not accept it.')
        if not reply.get('created',True):
            raise FailedPost('The server could not process the record.')
        #TODO: further process reply
        """
        The reply could look like this:
        {
          "accepted": true,
          "created": true,
          "status": {
            "l1": "green",
            "l2": "green",
            "l3": "green",
            "overall": "green"
          },
          "storage_recommendation": "none",
          "redispatch": {
            "active": null,
            "affected_units": null,
            "active_measures": null,
            "data_updated_at": null
          }
        }
        """


loginf("version %s" % VERSION)
