      program dump_obs
      implicit none
      integer lun
      parameter (lun = 11)
      character*8 subset, mode, rpid
      character*20 stsn
      integer idate, iret, ios, nlev, k
      real*8 hdrdat(10), obsdat(5,500)
      character*70 hdrtr, obstr, gpstr
      data hdrtr /
     & 'CLATH CLONH CLAT CLON YEAR MNTH DAYS HOUR MINU'/
      data obstr /'PRLC TMDB TMDP WDIR WSPD'/
      data gpstr /
     & 'CLATH CLONH CLAT CLON YEAR MNTH DAYS HOUR MINU TPWT'/
      character*240 fname
      integer ireadmg, ireadsb
      external ireadmg, ireadsb

      call get_command_argument(1, mode)
      call get_command_argument(2, fname)
      open(lun, file=fname, form='unformatted', access='sequential',
     &     status='old', action='read', iostat=ios)
      if (ios .ne. 0) then
         write(0,*) 'cannot open ', trim(fname)
         stop 1
      end if

      call openbf(lun, 'IN', lun)

      if (trim(mode) .eq. 'adpupa') then
         write(*,'(A)') 'subset,id,clath,clonh,clat,clon,year,mnth,
     &days,hour,minu,pres_hpa,temp_k,dewp_k,wdir,wspd'
         do while (ireadmg(lun, subset, idate) == 0)
            do while (ireadsb(lun) == 0)
               rpid = '        '
               call readlc(lun, rpid, 'RPID')
               call ufbint(lun, hdrdat, 9, 1, iret, hdrtr)
               call ufbint(lun, obsdat, 5, 500, nlev, obstr)
               do k = 1, nlev
                  write(*,1000) trim(subset), trim(rpid),
     &              hdrdat(1), hdrdat(2), hdrdat(3), hdrdat(4),
     &              int(hdrdat(5)), int(hdrdat(6)), int(hdrdat(7)),
     &              int(hdrdat(8)), int(hdrdat(9)),
     &              obsdat(1,k)/100.0, obsdat(2,k), obsdat(3,k),
     &              obsdat(4,k), obsdat(5,k)
               end do
            end do
         end do
      else if (trim(mode) .eq. 'gpsipw') then
         write(*,'(A)') 'subset,name,clath,clonh,clat,clon,year,mnth,
     &days,hour,minu,tpwt'
         do while (ireadmg(lun, subset, idate) == 0)
            do while (ireadsb(lun) == 0)
               stsn = '                    '
               call readlc(lun, stsn, 'STSN')
               call ufbint(lun, hdrdat, 10, 1, iret, gpstr)
               write(*,2000) trim(subset), trim(stsn(1:8)),
     &           hdrdat(1), hdrdat(2), hdrdat(3), hdrdat(4),
     &           int(hdrdat(5)), int(hdrdat(6)), int(hdrdat(7)),
     &           int(hdrdat(8)), int(hdrdat(9)), hdrdat(10)
            end do
         end do
      else
         write(0,*) 'unknown mode ', trim(mode)
         stop 1
      end if

      call closbf(lun)

 1000 format(A8,',',A,4(',',F12.4),5(',',I5),',',F9.1,',',F8.2,',',
     &       F8.2,',',F7.1,',',F7.1)
 2000 format(A8,',',A,4(',',F12.4),5(',',I4),',',F7.1)
      end program dump_obs
