# Creodias object storage

1\. [activate OpenStack CLI](https://creodias.docs.cloudferro.com/en/latest/accountmanagement/How-to-activate-OpenStack-CLI-access-to-Creodias-cloud-using-one-or-two-factor-authentication.html)

In a browser log in to the Creodias portal, open the management console for the cloud region you are using, and download the RC file.

Source the RC file and enter the password and OTP when prompted.

```bash
$ source <rc-file>
Please enter your OpenStack Password for project <project> as user <user>: 
Please enter One-Time Password from your Authenticator App:
```

check the connection by listing the containers

```bash
openstack container list
```

2\. [generate EC2 credentials](https://creodias.docs.cloudferro.com/en/latest/cloud/How-to-generate-ec2-credentials-on-Creodias.html)

```bash
openstack ec2 credentials create -c access -c secret
```

or list credentials with

```bash
openstack ec2 credentials list -c Access -c Secret
```

3\. [configure s3cmd](https://creodias.docs.cloudferro.com/en/latest/s3/How-to-access-private-object-storage-using-S3cmd-or-boto3-on-Creodias.html)

```bash
s3cmd -c s3cfg.txt --configure
```
Be careful to enter the settings correctly for the right cloud region.

the `-c` option specifies where to save the configuration file (default is `~/.s3cfg`)

test the connection

```bash
s3cmd -c s3cfg.txt ls
```

Further information on s3cmd can be found [here](https://creodias.docs.cloudferro.com/en/latest/s3/How-to-access-object-storage-from-Creodias-using-s3cmd.html)

4\. [enable CORS](https://creodias.docs.cloudferro.com/en/latest/networking/How-to-enable-CORS-while-accessing-Object-Storage-Containers-on-Creodias.html)

Check the properties of your container, in this case `leon-p6`.

```bash
$ s3cmd -c s3cfg.txt info s3://LEON-P6-aux-data
s3://wpl-stac/ (bucket):
   Location:  default
   Payer:     BucketOwner
   Expiration Rule: none
   Policy:    none
   CORS:      none
   ACL:       [censored]
```

enable CORS

```bash
$ s3cmd -c s3cfg.txt setcors cors.xml s3://LEON-P6-aux-data
```

check properties again

```bash
$ /usr/bin/s3cmd -c s3cfg.txt info s3://LEON-P6-aux-data
s3://wpl-stac/ (bucket):
   Location:  default
   Payer:     BucketOwner
   Expiration Rule: none
   Policy:    none
   CORS:      <CORSConfiguration xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><CORSRule><AllowedMethod>GET</AllowedMethod><AllowedOrigin>*</AllowedOrigin><AllowedHeader>*</AllowedHeader></CORSRule></CORSConfiguration>
   ACL:       [censored]
```

## Files

Push a directory (recursively) to the container, excluding Python files

```bash
s3cmd -c s3cfg.txt put -r ./natural-forests-2020/tiles s3://LEON-P6-aux-data/natural-forests-2020/
s3cmd -c s3cfg.txt put -r ./natural-forests-2020/STAC s3://LEON-P6-aux-data/natural-forests-2020/
s3cmd -c s3cfg.txt put -r ./mean-crops-24-25/tiles s3://LEON-P6-aux-data/mean-crops-24-25/
s3cmd -c s3cfg.txt put -r ./mean-crops-24-25/STAC s3://LEON-P6-aux-data/mean-crops-24-25/
```

## Check STAC browser

- https://browser.moregeo.it/external/s3.waw3-2.cloudferro.com/swift/v1/LEON-P6-aux-data/natural-forests-2020/STAC/collection.json
- https://browser.moregeo.it/external/s3.waw3-2.cloudferro.com/swift/v1/LEON-P6-aux-data/mean-crops-24-25/STAC/collection.json
